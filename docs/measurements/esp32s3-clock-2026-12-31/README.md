# ESP32-S3: why the clock reads the year 44763 (2026-12-31)

Since 2026-12-30 the ESP32-S3 board has read a date in the year 44763 after every reset. While it does, a peer that once accepted a handshake from the board holds a far-future TAI64N timestamp for the board's key. It then drops every handshake the board starts with a correct clock ([STATUS.md](../../upstream/STATUS.md)).

This is not a WireGuard problem. Three separate things combine to cause it.

## Answer

1. **A corrupted value in RTC memory.** ESP-HAL keeps the RTC time in `s_rtc_timer_retain_mem` (`esp_hw_support/esp_clk.c`). This structure is not cleared at reset and is protected only by a checksum. On the board, `rtc_time_us` holds **1.352 × 10¹⁸ µs (about 42,900 years)** and the checksum is valid, so the value survives every reset. `rtc_last_ticks` is normal: 8.5 × 10⁹ ticks, about 17 hours of a 141.8 kHz clock.
2. **NuttX starts the clock from that value.** With `CONFIG_RTC=y` and no `CONFIG_RTC_HIRES`, `clock_basetime()` uses `up_rtc_time()` (`arch/xtensa/src/common/espressif/esp_rtc.c`). That returns `esp_rtc_get_time_us() + boot_time`.
   - `boot_time` comes back as 0 after a reset, because the `g_rtc_saved_data` record that guards it is `RTC_DATA_ATTR`: initialised data, reloaded at every boot that is not a deep-sleep wake-up. Its magic is therefore invalid at each boot, and `up_rtc_initialize()` sets `boot_time` back to 0.
   - So a time set with `date -s` or by NTP does not survive a reset. The board starts at "RTC time since the value was last zeroed". Normally that is 1970 plus the hours since power-on: on 2026-12-30 at 11:58 JST it read `Jan 01 16:03:38 1970`. Now it is the corrupted value.
3. **The NTP client cannot correct an offset that does not fit in 32 bits.** `netutils/ntpclient` applies the offset through `ntp_secpart()`, which returns `int32_t`. For a local time this far off, `timespec2ntp()` also overflows (`tv_sec << 32`). So the client corrects only the time modulo 2³² seconds (136 years).
   - Measured: the board's clock is **real time + 314 × 2³² s**, to within the 36 s between the two readings. The 44763 that `date` prints is a time NTP has already "corrected".
   - At this boot NTP did call `clock_settime()`: the pending RTC request `g_rtc_to_set` holds `1350418409439` seconds.

What made the RTC value jump is **not proven**. The numbers fit an RTC counter that restarted from zero while RTC fast memory, and its valid checksum, were kept.
- The counter now reads 8.5 × 10⁹ ticks. At 136 to 150 kHz that puts the restart on 2026-12-30 between 16:26 and 18:04 JST, the period of the TCP bisect, the soak image flash (17:05) and the soak runs. Before that period (11:58 JST) the clock started at a normal 1970 value.
- In `esp_rtc_get_time_us()`, `ticks = rtc_this_ticks - rtc_last_ticks` is unsigned. A counter lower than `rtc_last_ticks` wraps it to nearly 2⁶⁴. The split multiplication then gives about `(cal mod 2¹⁹) × 2⁴⁵` µs. For a 141.4 kHz slow clock that is 1.35 × 10¹⁸ µs, the value found here. The board's slow clock measured 141.8 kHz.
- Ordinary resets did not repeat it. Three `esptool --after hard_reset` resets today kept the counter running: `rtc_last_ticks` rose from 8,532,934,810 to 8,560,811,287 ticks in 196.6 s, which is 141.8 kHz.

## How it was checked

All readings were taken on the board with NSH (`xd` on RAM, `date`, `uptime`). The image was the signed G5 image (nuttx `c963ad98c5`, apps `3c83e663b`). Symbol addresses come from that ELF.

| Item | Address | Value |
|---|---|---|
| `s_rtc_timer_retain_mem.rtc_time_us` | `0x600fffe8` | 1352416954553405196 µs |
| `s_rtc_timer_retain_mem.rtc_last_ticks` | `0x600ffff0` | 8560811287 |
| `g_rtc_saved_data` (magic, offset) | `0x50000028` | `0x0011223344556677`, 0 |
| `g_rtc_enabled`, `g_hr_timer_enabled` | `0x3fca1fac`, `0x3fca1fb4` | 1, 1 |
| `g_rtc_to_set.tv_sec` (last `clock_settime()` request) | `0x3fca3fa0` | 1350418409439 (the year 44763) |

- The first reading after the third reset was `Mon, Jan 21 16:51:00 44763`. That is real time plus 314 × 2³² s, minus 36 s.
- `xd` reads bytes. Peripheral registers such as `RTC_CNTL_STORE0..3` (`0x60008050`) need 32-bit reads and read back as 0, so the `boot_time` register itself could not be read. Its value at boot follows from item 2 above.
- `date -s` with the correct time, followed by `ntpcstart` for 40 s, kept the clock correct while the board ran. After the next reset it read 44763 again.

## What it means for this work

- The WireGuard code is right to refuse a handshake with an older timestamp. The PC is right to keep the newest timestamp it has seen. The fault is the board's clock.
- Until the RTC memory is cleared, every reset of this board starts at 44763. Board-initiated handshakes then keep working with a PC that has accepted 44763. They stop working with a PC that has seen a correct time since. In that state a handshake started from the PC (a ping from the PC) still works.
- A full power-off clears RTC memory. The checksum is then invalid and `esp_rtc_get_time_us()` starts again from zero.
- Confirmed on 2026-12-31: after the USB cable was out for a few seconds, `rtc_time_us` was 12357224 µs at boot and the clock started at `Jan 01 00:00:16 1970`.

## Found while recovering: wg0 takes the default route

After the power-off the clock stayed at 1970: NTP did not reach its server. The board could reach the router (192.168.0.1) but not 8.8.8.8. After `ifdown wg0` it reached both, and NTP set the clock within 5 s.

Without `CONFIG_NET_ROUTE`, `netdev_findby_ripv4addr()` sends traffic outside every local subnet to `netdev_default()`, the first device in registration order that is up. The driver registers `wg0` at start-up, before Wi-Fi, which registers late. So while `wg0` is up it takes all off-subnet traffic, and the tunnel drops whatever its allowed-ips do not cover. On this board that left a loop: no NTP, a 1970 clock, the PC refusing the board's handshakes, and no tunnel.

It did not show before because the clock started from the corrupted value, and the PC had accepted that value. The cause is `netdev_default()` in the NuttX core, not the driver. A fix that prefers a device with a default router is on `pr-2612s/netdev-default-router`, with before and after logs in [evidence/netdev-default-2026-12-31](../../upstream/evidence/netdev-default-2026-12-31/README.md). Whether to submit it is in [STATUS.md](../../upstream/STATUS.md).


## Possible upstream reports (owner decides; nothing was sent)

- **`netutils/ntpclient`: offsets beyond ±2³¹ s are applied modulo 2³² s.** A clock that is far off is left far off. The same limit means a board that starts at 1970 can no longer be corrected after 2038-01-19. A fix would step the clock to the server's time when the offset does not fit, rather than adding a truncated offset. This one is clear from the code and the measurement.
- **Espressif `esp_rtc.c`: time set by `date` or NTP is lost at every reset.** This happens because the record that guards `boot_time` is `RTC_DATA_ATTR`. It may be intended (there is no battery-backed RTC), but then `up_rtc_initialize()` keeping `boot_time` across a reset has no effect.
- **ESP-HAL `esp_rtc_get_time_us()`: an RTC counter lower than the saved tick count wraps to a huge time.** This needs the trigger to be reproduced first. It is the same code as ESP-IDF, so it would go to Espressif.
