# Short soak and Spresense latency (2026-12-30)

Step 4 of issue #23. Planned as 12-hour runs, stopped after about 35 minutes
by the owner's decision: hardware tests are kept to about ten minutes from
here on. These are short runs, not soak results in the usual sense.

## Files

| File | Contents |
|---|---|
| `esp32s3-samples.csv` | One row a minute: heap, IOB pool (`g_iob1`), TCP write buffers, handshake age and count, `wg0` counters, CPU, stack high-water mark of each task. |
| `esp32s3-events.csv` | Load phases, the TCP rate of each, the Wi-Fi drop and its recovery times. |
| `esp32s3-ping.csv` | PC → board pings over `wg0` and over `wlan0`, once a second, one row per 30-ping batch. |
| `spresense-samples.csv` | Every 5 minutes: heap, stacks, handshakes, byte counts. |
| `spresense-events.csv`, `spresense-ping.csv` | As above; pings of 32 and 1300 bytes over `wg0`. |
| `spresense-ping-rtt.csv` | Every RTT of the latency comparison below. |

Scripts: `scripts/kernel/soak-esp32s3.py`, `scripts/kernel/soak-spresense.py`.
Console logs are kept locally only (`output/`).

## Set-up

- **ESP32-S3 DevKit**, image `output/esp32s3-kwg-soak`: the series with the TX
  back-pressure fix, the USB-Serial/JTAG low-level output fix
  (`docs/upstream/esp32s3-usbserial-lowputc-draft.md`),
  `NET_SEND_BUFSIZE=16384`, `DEBUG_ASSERTIONS`, `NETDEV_STATISTICS`.
  Every 15 minutes: TCP board → PC 3 min, TCP PC → board 2 min, UDP PC → board
  at 10 Mbit/s 1 min, then idle. One Wi-Fi drop (`wapi disconnect`, 30 s) in
  the second cycle.
- **Spresense + iS110B**, image `hw-images/spresense-kernel-headless.spk`
  (nuttx-13.0.1 + the driver + the #9 fix). Load only from PC pings.
- Peer: WireGuard for Windows on the same LAN.

## Results

| | ESP32-S3 (37 min) | Spresense (35 min) |
|---|---|---|
| Hangs / reboots / lost USB console | 0 / 0 / 0 | 0 / 0 / — |
| `wg0` pings answered | 2165 / 2220 (97.5 %, the misses are during load) | 32 B: 2156 / 2160, 1300 B: 2159 / 2160 |
| Handshakes | 19 (about every 2 minutes, REKEY_AFTER_TIME) | 6 |
| Heap used at rest | 83 016 B after every load cycle | 43 760 B throughout |
| IOB pool at rest | 0 of 100 used after every cycle; peak 99, no waiter | — |
| TCP board → PC under the console sampling | 1.35–1.42 Mbit/s | — |

Stack high-water marks on the ESP32-S3 (bytes): `wg_rx` 2000 of 6080,
`netdev-wlan0` 1328, `wifi` 2528, `init_main` 2576, `iperf` 1968,
`telnetd` 1360. `NTP_daemon` uses 1584 of 1960 (81 %, flagged by `ps`);
that is the NTP client's default stack, not part of this series.

**Wi-Fi drop** (`wapi disconnect wlan0` for 30 s, then `wapi reconnect wlan0`
from the saved configuration): associated again after 23 s, `wg0` carried a
ping after 26 s, same DHCP address.

The other three drops were run on their own afterwards (2026-12-30 23:37,
`soak-esp32s3.py --drops-only --drops-from 1`, same image, no load,
[esp32s3-wifi-drops-events.csv](esp32s3-wifi-drops-events.csv)):

| Drop | Wi-Fi associated again | `wg0` ping again | DHCP address |
|---|---|---|---|
| `wapi disconnect`, 30 s (above) | 23 s | 26 s | same |
| `ifdown wlan0`, 30 s | 31 s | 40 s | same |
| `wapi disconnect`, 240 s | 23 s | 26 s | same |
| `ifdown wlan0`, 240 s | 31 s | 35 s | same |

The times count from the reconnect command, not from the start of the drop.
240 s is longer than REJECT_AFTER_TIME (180 s), so the old session had
expired and only a new handshake could bring the tunnel back. Three
handshakes were seen during the run. No hang, reboot or lost console.

The board stopped twice in earlier long loads (#25). That did not happen in
37 minutes; a short run may not catch it.

## Spresense latency: `wg0` against `wlan0`

PC → board pings, 2 × 25 per size and path, interleaved:

| Size | `wlan0` p50 / mean | `wg0` p50 / mean |
|---|---|---|
| 32 B | 5 / 6.0 ms | 7 / 7.4 ms |
| 512 B | 5 / 6.1 ms | 8 / 10.5 ms |
| 1300 B | 6 / 8.2 ms | 11 / 14.8 ms |

This is not the cost of WireGuard alone. On Spresense the GS2200M module
answers a `wlan0` ping itself; the packet never reaches NuttX. A `wg0` ping
crosses SPI to the CXD5602 both ways, through usrsock, the driver and the
kernel IP stack, and is decrypted and encrypted on the way.

## Why there is no Spresense throughput figure

With `CONFIG_NET_USRSOCK`, `psock_socket()` gives every application socket to
the usrsock daemon (GS2200M) first and falls back to the kernel stack only if
the daemon refuses (`-ENOSYS`, `-ENOTSUP`, `-ENETDOWN`). An application
socket on Spresense therefore lives on the module and never sees `wg0`: a
TCP server started on the board (`tcpserver`, port 5471) was not reachable at
the tunnel address. Inside the tunnel only what the kernel answers itself
(ICMP) works. The driver's own outer UDP socket going to the module is what
makes the tunnel work at all; the inner side is the limitation.

This is a property of usrsock boards, not of the driver, but it limits what
`wg0` is good for on them and belongs in the driver documentation.
