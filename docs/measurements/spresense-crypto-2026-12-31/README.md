# Spresense: speed of the WireGuard crypto, next to ESP32-S3 (2026-12-31)

The owner asked (2026-12-31): can the performance test be run on Spresense too?

A TCP throughput test like the ESP32-S3 one cannot be run on Spresense. On this board an application socket goes to the Wi-Fi module (usrsock), not to `wg0`. Only what the kernel answers itself, such as ping, goes through the tunnel ([soak-2026-12-30](../soak-2026-12-30/README.md#why-there-is-no-spresense-throughput-figure)). Ping latency over `wg0` was measured there.

What can be run is the on-target crypto benchmark (`wgbench`) that was run on ESP32-S3. It times the same primitives the driver uses. That compares the two CPUs and gives an upper bound for what the crypto alone would allow.

## Answer

- **ChaCha20-Poly1305 is as fast on Spresense as on ESP32-S3**, and slightly faster at the tunnel MTU: 347 µs for a 1420-byte packet against 370 µs. That is about 32 Mbit/s of encryption on either board, so neither is limited by the cipher.
  - ESP32-S3 sends TCP through `wg0` at 1.5 Mbit/s, and the profile puts the cost in the second pass through the network stack ([esp32s3-wg-prof-2026-12-31](../esp32s3-wg-prof-2026-12-31/README.md)). On Spresense the GS2200M module behind SPI is the narrower path.
- **BLAKE2s is about 1.8 times slower on Spresense** (463 µs against 251 µs for 1420 bytes). It is used only in the handshake and for cookies, not for each data packet.
- **One X25519 takes 12.7 ms on Spresense and 14.2 ms on ESP32-S3.** A handshake does a few of them, so it costs tens of milliseconds of CPU on either board. That matters only at the handshake, about every two minutes.

| Primitive | Bytes | Spresense µs/call | ESP32-S3 µs/call | Spresense ÷ ESP32-S3 |
|---|---|---|---|---|
| ChaCha20-Poly1305 encrypt | 64 | 41.2 | 33.3 | 1.24 |
| ChaCha20-Poly1305 encrypt | 512 | 138.6 | 142.2 | 0.97 |
| ChaCha20-Poly1305 encrypt | 1420 | 347.1 | 369.8 | 0.94 |
| ChaCha20-Poly1305 decrypt | 64 | 42.5 | 34.2 | 1.24 |
| ChaCha20-Poly1305 decrypt | 512 | 139.8 | 142.9 | 0.98 |
| ChaCha20-Poly1305 decrypt | 1420 | 348.4 | 370.9 | 0.94 |
| BLAKE2s | 64 | 27.0 | 14.3 | 1.89 |
| BLAKE2s | 1420 | 462.7 | 251.0 | 1.84 |
| X25519 (one scalar multiplication) | — | 12726.4 | 14236.1 | 0.89 |

Run 1 of each board. Both Spresense runs gave the same numbers. ESP32-S3 runs 1 and 2 differ by less than 0.5 %.

The cores differ more than the clocks:
- Spresense: CXD5602, Arm Cortex-M4F. Sony's specification gives 156 MHz. The clock was not measured here.
- ESP32-S3: Xtensa LX7 at 240 MHz.

The Cortex-M4 does a rotate as part of an ordinary instruction, and ChaCha20 is mostly add, rotate and XOR. That is a likely reason why ChaCha20 runs as fast at the lower clock. It was not checked at instruction level. The same C code is compiled for both. There is no assembly or hardware crypto in either path.

## How it was run

- **Image**: nuttx `pr-2612s/doc-system-wg` (`c963ad98c5`) + `pr-2612s/rtc-tick-fallback` (PR-K0, needed for Spresense to boot), apps `pr-2612s/system-wg` (`3c83e663b`) + `scripts/kernel/wgbench`. Configuration: `spresense:wifi`, iS110B v1.0C, WireGuard and crypto enabled, no Wi-Fi credentials. FLAT build.
- **Toolchain**: arm-none-eabi-gcc in the `wgk:2612-arm` container. Flashed with `flash_writer.exe` at 115200 baud.
- **Method**: `wgbench` on the NSH console, network idle, twice. Each case runs for at least 2 s of `CLOCK_MONOTONIC` time.
- **Afterwards**: the board was put back on `hw-images/spresense-kernel-headless.spk`.
- **ESP32-S3 numbers**: [esp32s3-wg-perf-2026-12/crypto-bench.csv](../esp32s3-wg-perf-2026-12/crypto-bench.csv).

Files:

| File | Contents |
|---|---|
| `crypto-bench.csv` | Both runs, same columns as the ESP32-S3 CSV |
| `raw/wgbench-run1.txt`, `raw/wgbench-run2.txt` | Console output |
