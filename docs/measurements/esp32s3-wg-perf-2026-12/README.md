# ESP32-S3: throughput, latency and CPU through `wg0` (2026-12-30)

Measurements of the in-kernel WireGuard driver (`drivers/net/wireguard`) on an
ESP32-S3 over real Wi-Fi. Each run measures the same traffic twice: once over
`wlan0` directly and once through the `wg0` tunnel. The tunnel's cost is the
difference between the two.

These are numbers from one board, one access point and one PC, taken on one day.
They are not a benchmark of WireGuard on NuttX in general.

## Files

| File | Contents |
|---|---|
| `summary.csv` | One row per build × path (`wlan0`/`wg0`) × metric: number of runs, mean, min, max. Start here. |
| `results.csv` | Every metric of every run, in long format, with a description and unit for each metric. |
| `ping-samples.csv` | Every individual ping round-trip time (50 per test). |
| `netdev-counters.csv` | `ifconfig` counters for `wlan0` and `wg0` at the start and end of each run, and the difference. Only for builds with `CONFIG_NETDEV_STATISTICS`. |
| `heap-vs-iob.csv` | Heap left on the board for each `CONFIG_IOB_NBUFFERS` value. |
| `crypto-bench.csv` | On-target timing of the driver's crypto primitives (`wgbench`), two runs. |
| `stack-version-tcp.csv` | `wlan0` TCP board → PC with no WireGuard at all, nuttx-13.0.1 against the master the series is based on. |
| `bisect-tcp.csv` | Every step of the `git bisect` that found the cause of that difference: commit, verdict, runs. |
| `sndbuf-confirm.csv` | A/B of the commit found and its parent, and master with `CONFIG_NET_SEND_BUFSIZE` set. No WireGuard. |
| `raw/*.json` | The script's record of each run: build label, every parsed number, the ping samples and the `ifconfig` output. |
| `raw/*.log` | The board console of each run. Keys and Wi-Fi credentials are filtered out. Only tunnel addresses appear. |
| `raw/bisect-tcp.log`, `raw/sndbuf-confirm.*` | Logs of the bisect and of the A/B. |
| `raw/build-sources.txt` | nuttx and nuttx-apps commits of each image. |
| `raw/invalid/` | Two runs that are **not data**: the board's clock was at 1970 after NTP failed at boot, so the Windows peer rejected the handshake and `wg0` carried nothing. They were rerun. |

The CSVs are generated from `raw/` by `scripts/kernel/perf-to-csv.py`.

## Setup

```
ESP32-S3 (NuttX, wlan0 + wg0 10.10.0.2) ──2.4 GHz── AP ──5 GHz── PC (Windows, WireGuard 10.10.0.1)
```

| | |
|---|---|
| Board | ESP32-S3 DevKit, `esp32s3-devkit` with Wi-Fi, flat build, 2.4 GHz Wi-Fi |
| PC | Windows 11 Pro 10.0.26300, Intel Core Ultra 5 125U, Wi-Fi 802.11ac 5 GHz (channel 40) |
| Peer | WireGuard for Windows 1.1.1 |
| Traffic tool | `iperf` on the board (nuttx-apps `netutils/iperf`). A small Python 3.13.2 sender/sink on the PC (in `verify-esp32s3-perf.py`), not iperf. |
| Path | Board and PC both go through the same access point; they are not on a wired link. |
| Images | Built by `scripts/kernel/build-esp32s3-kwg-perf.sh`. Commits are in `raw/build-sources.txt`. |

## Method

`scripts/kernel/verify-esp32s3-perf.py COM7 --label "<build>"` drives the board over its serial console and runs the PC side itself. For each path (`wlan0`, then `wg0`):

1. **Ping, idle:** 50 Windows pings to the board.
2. **TCP board → PC:** `iperf -c <pc> -B <board> --time=20`. The PC counts the bytes it receives. The board's own report is kept too (`tcp_tx_board_mbps`).
3. **UDP board → PC:** `iperf -c <pc> -B <board> -u --len=1372 --time=20`. The board reports what its `sendto()` accepted. The PC counts what arrived. The difference is the loss between them.
4. **TCP PC → board:** `iperf -s -B <board>` on the board, and the PC sends for 20 s.
5. **UDP PC → board:** the PC sends 1372-byte datagrams paced at 20 Mbit/s for 20 s. The board reports what it received.
6. **Ping under load:** 50 pings while the board sends TCP.
7. **CPU:** 100 minus the `Idle_Task` CPU column of `ps` (`SCHED_CPULOAD_SYSCLK`), sampled when idle and in the middle of each TCP direction.

`-B` (bind) matters on both client and server: without it iperf picks `wlan0`'s address as source, and the "tunnel" test does not use the tunnel.

## Builds

| Label in the CSVs | What it is |
|---|---|
| `baseline` | First run, `a01cb092cf` (the rebased candidate series) without statistics. |
| `a01cb092cf baseline +NETDEV_STATISTICS` | The same series with `NET_STATISTICS` + `NETDEV_STATISTICS`, so the driver's drop counters are visible. 3 runs. |
| `7448ad1b6a TX backpressure fix` | First version of the TX fix (below). Counted transmitted packets twice. 1 run. |
| `611c277c1b TX backpressure fix` | The fix as it stands. 3 runs. |
| `611c277c1b fix, NET_TCP_DELAYED_ACK off` | The fix + delayed ACK off. 1 run. |
| `611c277c1b fix, IOB_NBUFFERS 160/240/320` | The fix + more I/O buffers (default 100). 1 run each. |
| `611c277c1b fix, DELAYED_ACK off + IOB_NBUFFERS 160` | Both changes. 1 run. |
| `611c277c1b fix, NET_SEND_BUFSIZE 16384` | The fix + an explicit TCP send buffer (see "The NuttX version matters", below). 3 runs. |

## Results (means; `wlan0` / `wg0`, Mbit/s unless noted)

| Build | TCP board→PC | TCP PC→board | UDP board→PC received | UDP board→PC loss | Ping p50 idle / load (wg0) |
|---|---|---|---|---|---|
| baseline + stats (3 runs) | 1.68 / 0.96 | 1.54 / 0.80 | 3.45 / **0.95** | 0.1 % / **79.7 %** | 14 / 19 ms |
| TX fix `611c277c1b` (3 runs) | 1.65 / 0.95 | 1.67 / 0.85 | 3.74 / **2.04** | 0.5 % / **3.3 %** | 14 / 19 ms |
| fix + delayed ACK off | 1.62 / 0.92 | 1.57 / 0.75 | 3.38 / 2.06 | 0 / 3.3 % | 13 / 18 ms |
| fix + IOB 160 | 2.44 / 1.25 | 2.50 / 1.31 | 3.79 / 2.07 | 0 / 2.4 % | 14 / 27 ms |
| fix + IOB 240 | 2.72 / 1.37 | 3.36 / 1.53 | 3.43 / 1.99 | 0 / 1.5 % | 11 / 43 ms |
| fix + IOB 320 | 2.88 / 1.46 | 4.00 / 1.77 | 3.61 / 2.08 | 0 / 2.3 % | 9 / 55 ms |
| **fix + `NET_SEND_BUFSIZE` 16384 (3 runs)** | **2.95 / 1.59** | 2.06 / 0.91 | 3.46 / 2.12 | 0 / 0.2 % | 8 / 55 ms |

CPU busy while the board sends TCP: about 83–90 % on `wlan0` and 91 % on `wg0` with the default buffers. It is 97–100 % with 160 or more buffers.

UDP PC → board, offered at 20 Mbit/s: about 19.6 Mbit/s arrives over `wlan0` and about 1.2–1.8 Mbit/s over `wg0` (loss above 90 %). See open points.

### Heap cost of IOBs

| `IOB_NBUFFERS` | Heap free after a run |
|---|---|
| 100 (default) | 182 528 B |
| 160 | 154 688 B |
| 240 | 117 568 B |
| 320 | 80 448 B |

Each buffer costs about 424 B of heap (`IOB_BUFSIZE` 400 + header).

## What the numbers say

1. **The tunnel roughly halves throughput** on this board: TCP 2.95 → 1.59 Mbit/s once the send-buffer limit below is lifted (1.65 → 0.95 with the master default), UDP 3.7 → 2.0 Mbit/s. In the TCP case both paths then run the CPU at 100 %, so `wg0` costs about 1.9 times the CPU per bit of `wlan0`. Crypto explains only a small part of that (see `wgbench` below); the rest is per-packet work that has not been profiled yet. A likely part is that every packet goes through the IP stack twice (inner TCP on `wg0`, then outer UDP on `wlan0`), with a copy in between.
2. **UDP through `wg0` lost 80 % before the fix, 3 % after.** `wg_transmit()` dropped packets when its 4-entry TX queue was full and still reported success, so the stack kept handing it more. The driver's error counter in `netdev-counters.csv` (7709 drops in 20 s) matches the missing datagrams (about 7300). The fix returns `-EBUSY` *before* encrypting, so no nonce is spent. The upper half requeues the packet and stops, and the driver calls `netdev_lower_txdone()` when a slot frees. It is on the local branch `perf/wg-tx-backpressure` and not yet part of the submitted series. TCP was unaffected because its congestion control backs off on loss.
3. **TCP from the board is limited by a default in the NuttX TCP stack, not by WireGuard.** Even `wlan0` alone reaches only 1.65 Mbit/s on master with 100 buffers. Since upstream `24457324fd` a TCP connection may queue only 1/8 of the free I/O buffers, which is 3000 bytes here (next section). More IOBs raise that limit, which is why both paths improved with them: `wlan0` 1.65 → 2.88 Mbit/s, `wg0` 0.95 → 1.46 Mbit/s at 320 buffers. Setting `CONFIG_NET_SEND_BUFSIZE=16384` does better (2.95 / 1.59) with no extra heap. More IOBs cost heap (about 102 KB more at 320). Both ways add latency under load (ping p50 on `wg0` 19 → 55 ms), because more data queues ahead of the ping. Delayed ACK made no difference.

## Crypto cost (`wgbench`)

`scripts/kernel/wgbench` is a small FLAT-only app that times the kernel functions the driver calls, on the board, with the network idle. It is built into the image with `BENCH=1 build-esp32s3-kwg-perf.sh`. Two runs agree to within 1 %:

| Primitive | Size | Time per call | Rate |
|---|---|---|---|
| ChaCha20-Poly1305 encrypt | 64 B | 33 µs | 15 Mbit/s |
| | 512 B | 142 µs | 29 Mbit/s |
| | 1420 B | 370 µs | 31 Mbit/s |
| ChaCha20-Poly1305 decrypt | 1420 B | 371 µs | 31 Mbit/s |
| BLAKE2s | 64 B / 1420 B | 14 µs / 251 µs | 36 / 45 Mbit/s |
| X25519, one scalar multiplication | — | 14.2 ms | — |

At the 1–2 Mbit/s `wg0` actually carries, the AEAD takes about 5–7 % of the CPU. **Software crypto is not what limits the tunnel on this board.** The talk's guess that crypto would be the next bottleneck is not supported. A handshake needs a few scalar multiplications per side, so X25519 costs tens of milliseconds per handshake, once every two minutes.

## The NuttX version matters more than WireGuard

The same `wlan0` TCP test, with no WireGuard in the image, on the two NuttX versions (`stack-version-tcp.csv`). The images were flashed alternately, two runs per flash:

| NuttX | TCP board → PC | CPU busy |
|---|---|---|
| nuttx-13.0.1 (`cec617dfbc`) | 3.54, 3.56, 3.72, 3.25 Mbit/s | 97–100 % |
| master `cc6d5de3c5` (base of the submitted series) | 1.97, 1.84, 1.83 Mbit/s | 75–87 % |

On master the board sends about half as much while its CPU is *less* busy, so it is waiting on something rather than computing. It is not related to WireGuard.

**Cause, found by `git bisect`** (`bisect-tcp.csv`, `scripts/kernel/esp32s3-tcp-bisect.py`): between the 13.0.1 branch point `34e0663e2d` (3.8 Mbit/s) and `cc6d5de3c5`, the first slow commit is

    24457324fd net/tcp: Limit the buffers of a connection by default.   (apache/nuttx#22089)

With `CONFIG_NET_SEND_BUFSIZE=0` (the default), that commit limits a TCP connection's write buffers to `(IOB_NBUFFERS − IOB_THROTTLE) × IOB_BUFSIZE / 8`. That is `(100 − 40) × 400 / 8 = 3000` bytes on `esp32s3-devkit:wifi`, two full segments. A sender with only 3000 bytes in flight over a 14 ms round trip manages about 1.7 Mbit/s, which is what master does. The commit protects other connections from one that takes the whole pool, and fixes a stall over loopback. Only the size of the default on a small pool is the problem.

Confirmed by A/B on the same board (`sndbuf-confirm.csv`, 3 runs each, no WireGuard):

| NuttX | TCP board → PC | CPU busy |
|---|---|---|
| `c9028e2ec5` (parent) | 3.51 Mbit/s | 99–100 % |
| `24457324fd` | 1.96 Mbit/s | 83–88 % |
| master `cc6d5de3c5` | 1.87 Mbit/s | 77–90 % |
| master + `NET_SEND_BUFSIZE=8192` | 2.98 Mbit/s | 96–100 % |
| master + `NET_SEND_BUFSIZE=16384` | 3.29 Mbit/s | 96–100 % |

A draft report for upstream is in [`docs/upstream/tcp-default-sndbuf-regression-draft.md`](../../upstream/tcp-default-sndbuf-regression-draft.md). It is not filed.

## Comparing with the apps implementation

The talk quoted about 260 KiB/s (about 2.1 Mbit/s) TCP for the earlier apps implementation (`nuttx_port/apps/netutils/wireguard`, NET_TUN). It could not be remeasured under identical conditions:

- **It does not build on current master.** It uses the `struct pollfd` `arg`/`cb` fields, which upstream has removed. The kernel driver has no such dependency.
- On nuttx-13.0.1 (`scripts/kernel/build-esp32s3-apps-perf.sh`) it builds and the tunnel comes up. But the measurement script does not fit 13.0.1's older `iperf`: different options, and servers that do not exit. After one partial run the board stopped sending entirely. No `wg0` numbers were obtained.

Given the section above, a 13.0.1 figure would not be comparable with the master figures anyway.

## Open points

- **UDP PC → board through `wg0` loses over 90 % at 20 Mbit/s offered.** It reaches 1.2–1.8 Mbit/s against about 19.6 over `wlan0`. Software decryption on the board is the likely limit, but `wg0` also shows receive drops in `netdev-counters.csv`. `wg0` `rx_dropped` grows by about 4 200–5 900 per run on every build, mostly during this test. Not yet investigated.
- After the fix, about 135 outer `sendto()` calls per run still fail with `EAGAIN` because the Wi-Fi side is full (about 0.6 % of packets in the UDP test). They are counted as `wg0` TX errors. With more IOBs this falls to 34–95.
- **The board stopped responding twice after long heavy traffic** (no serial, network or telnet). It recovered with a hard reset. The cause is unknown and it has not been reproduced on demand.
- NTP sometimes fails at boot. The clock then stays at 1970 and the Windows peer rejects the handshake (TAI64N replay protection). The measurement script sets the board's date from the PC when the tunnel is down. The two runs in `raw/invalid/` are from before that.
- `wg0` costs about 1.9 times the CPU per bit of `wlan0` when TCP is CPU-bound, and crypto is only a small part of it. Where the rest goes has not been profiled.
- The IOB variants were measured once each. The default and fixed builds were measured three times.
