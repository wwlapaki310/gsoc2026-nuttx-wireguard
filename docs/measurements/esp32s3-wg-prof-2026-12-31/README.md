# ESP32-S3: where the time goes in wg0 (2026-12-31)

Question from the owner (2026-12-30): `wg0` uses about 1.9 times the CPU per bit of `wlan0`, and crypto explains only a small part of it ([esp32s3-wg-perf-2026-12](../esp32s3-wg-perf-2026-12/README.md)). Where does the rest go, and can it get better?

## Answer

- **The biggest single cost is sending the encrypted packet a second time through the network stack.** `psock_sendto()` of the outer UDP datagram takes **37 %** of the run while the board sends TCP through `wg0`. That is about **3.3 times the encryption** (11 %).
- **Crypto is about 15 % in total**: encryption of the data (11 %) plus decryption of the returning TCP ACKs (4 %).
- **The extra copies and the allocation per packet are small**: copy out of the IOB, copy into the crypto buffer, and `kmm_malloc()` plus copy into the outbound queue add up to about 3 %.
- **Receiving the ACKs costs as much as encrypting**: decrypt plus handing the inner packet to the stack (`netdev_lower_rxready()`) is about 14 % of the run.
- In `ps` the work moves from the application to the driver thread. On `wlan0`, iperf uses 48 % of the CPU and the Wi-Fi task 42 %. On `wg0`, `wg_rx` uses 49 %, the Wi-Fi task 31 % and iperf only 16 %.

So the likely improvement is in the path, not in the cipher. The UDP socket send could be replaced by handing the datagram straight to the outer device, the way Linux does with `udp_tunnel_xmit_skb()`. That would take out the second pass through the UDP layer, the socket locking and one copy. It is a design change for after the merge, not a fix. A faster ChaCha20 would save at most about 11 %.

## Numbers

TCP for 20 s, NuttX `iperf` on the board, Python sink or sender on the PC. Same AP and PC as the earlier measurements. Image: the candidate driver plus local profiling counters (`perf/wg-prof`, not pushed), `CONFIG_NET_SEND_BUFSIZE=16384`, `CONFIG_ARCH_PERF_EVENTS`, 240 MHz.

| Run | TCP Mbit/s |
|---|---|
| wlan0, board → PC | 2.88 |
| wg0, board → PC | 1.50 |
| wlan0, PC → board | 1.91 |
| wg0, PC → board | 0.86 |

The rates match the earlier measurements (2.95 / 1.59 for TCP board → PC), so the counters did not change the picture.

Board → PC through `wg0` ([stages.csv](stages.csv), share of the measured time):

| Stage | Calls | Cycles per call | Share |
|---|---|---|---|
| outer `psock_sendto()` + `kmm_free()` | 1447 | 759 k | **37.5 %** |
| encrypt (ChaCha20-Poly1305) | 1447 | 231 k | 11.4 % |
| `wg_transmit()` in total (includes encrypt and queueing) | 2832 | 174 k | 16.8 % |
| `netdev_lower_rxready()`, inner ACK into the stack | 707 | 280 k | 6.8 % |
| process a received datagram (includes decrypt) | 707 | 285 k | 6.9 % |
| decrypt | 707 | 174 k | 4.2 % |
| `kmm_malloc()` + copy into the outbound queue | 1447 | 34 k | 1.7 % |
| copy out of the IOB | 2832 | 7 k | 0.7 % |
| zero + copy into the crypto buffer | 1447 | 9 k | 0.5 % |
| poll set-up, timers | 418 | 18 k / 14 k | 0.5 % |

Per-thread CPU from `ps` in the middle of each run ([threads.csv](threads.csv)):

| Run | Top threads |
|---|---|
| wlan0, board → PC | iperf 48 %, wifi 42 %, netdev-wlan0 8 % |
| wg0, board → PC | **wg_rx 49 %**, wifi 31 %, iperf 16 % |
| wlan0, PC → board | idle 32 %, wifi 31 %, iperf 20 %, netdev-wlan0 15 % |
| wg0, PC → board | **wg_rx 42 %**, idle 25 %, wifi 23 % |

## How to read this

- The counters read the CPU cycle counter at the start and end of each stage. This is **elapsed time**, not CPU time. A stage that is preempted, for example by the Wi-Fi task at priority 253, includes the time the other task ran. The micro-benchmark (`wgbench`, network idle) gives 370 µs per 1420-byte encryption. Here it is 0.96 ms, so the stages are inflated by about 2.5 times. The **ratios** between stages are the useful part, not the absolute times.
- `wg_transmit()` is called twice as often as a packet is encrypted. Half of the calls return `-EBUSY` because the 4-entry outbound queue is full (the TX fix), and the upper half tries again later. Each of those calls copies the packet out first and then throws the copy away. Moving the queue check before the copy would save about 0.3 %. That is not worth changing the reviewed code for.
- One run of each kind, 20 s each. That is enough to rank the stages, which differ by factors, not to measure small differences.

## Seen on the way: the board's clock and the PC's timestamp record

After one boot of this image the board's clock read the year 44763. The clock then ran at the normal rate, so the wrong value came from whatever set it at boot. `NTP_daemon` was at 91 % of its stack. Its stack was at 81 % in the earlier soak, so it is a likely suspect, but this was not proven.

A WireGuard peer accepts a handshake only if its timestamp is later than the last one it saw from that key. If the PC accepted one handshake with that far-future time, it now refuses every handshake the board starts with the correct time. Handshakes that the PC starts still work, because the responder sends no timestamp. That matches what was seen: board-initiated handshakes went unanswered, and a ping from the PC brought the tunnel up at once. The driver documentation already describes this limitation ("TAI64N after a reboot on boards without reliable time"). This shows how it looks in practice. Restarting the tunnel on the PC clears the record.

To look into next: why the time went wrong at boot (the NTP client or something else). It is not part of the WireGuard series.

## Files

- [stages.csv](stages.csv): stage, calls, cycles, cycles per call, share, for each run
- [threads.csv](threads.csv): per-thread CPU from `ps`
- [rates.csv](rates.csv): TCP rates
- [board.txt](board.txt): `uname -a` of the image
- [raw/](raw/): the console of each run (keys masked)
- [perf-wg-prof.patch](perf-wg-prof.patch): the counters, two commits on top of the soak branch (`a3dc2697ab`); local only, never for upstream
- Script: [scripts/kernel/prof-esp32s3-wg.py](../../../scripts/kernel/prof-esp32s3-wg.py)
