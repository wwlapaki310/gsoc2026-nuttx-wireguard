# TCP send rate halved on small-IOB boards since 24457324fd: issue draft for apache/nuttx

Found while measuring the in-kernel WireGuard driver on an ESP32-S3 DevKit.
Nothing here involves WireGuard: the images below are stock
`esp32s3-devkit:wifi` plus `netutils/iperf`, and the test is plain TCP over
`wlan0`. Status: **draft, not filed** (2026-12-30). Data:
[`docs/measurements/esp32s3-wg-perf-2026-12/`](../measurements/esp32s3-wg-perf-2026-12/)
(`bisect-tcp.csv`, `sndbuf-confirm.csv`, `raw/bisect-tcp.log`).

Suggested title: `net/tcp: the default send buffer of 24457324fd is 3000 bytes
on esp32s3-devkit:wifi and halves TCP TX`

Related: apache/nuttx#22089 (the PR that added the default limit).

---

## Symptom

TCP from the board to a PC over Wi-Fi (`iperf -c <pc> -t 20`, PC counts the
bytes) on `esp32s3-devkit:wifi`:

| NuttX | TCP TX (mean of 3 × 20 s) | CPU busy |
|---|---|---|
| `nuttx-13.0.1` | 3.5 Mbit/s | 97–100 % |
| `c9028e2ec5` (parent of 24457324fd) | 3.51 Mbit/s | 99–100 % |
| `24457324fd` | **1.96 Mbit/s** | 83–88 % |
| master `cc6d5de3c5` | **1.87 Mbit/s** | 77–90 % |
| master + `CONFIG_NET_SEND_BUFSIZE=8192` | 2.98 Mbit/s | 96–100 % |
| master + `CONFIG_NET_SEND_BUFSIZE=16384` | 3.29 Mbit/s | 96–100 % |

The board sends about half as much while its CPU is *less* busy: it waits,
it does not compute. Same board, same AP, same PC; the images were flashed
one after the other.

## Bisect

`git bisect` between the merge-base of `nuttx-13.0.1` and master
(`34e0663e2d`, 3.8 Mbit/s) and `cc6d5de3c5` (1.9 Mbit/s), one build + flash
+ 2–4 runs per step, threshold 2.6 Mbit/s. 15 steps measured, 4 skipped
(console did not answer, or iperf did not connect). The steps fall cleanly
on either side (good ≥ 2.9, bad ≤ 2.2 Mbit/s); one bad step, `1a1a960112`,
sent almost nothing (0.01 Mbit/s), which looks like a separate, short-lived
problem in that range. The first bad commit is

    24457324fd net/tcp: Limit the buffers of a connection by default.

The A/B above (`c9028e2ec5` against `24457324fd`, 3 runs each) confirms it,
and setting `CONFIG_NET_SEND_BUFSIZE` on master brings the rate back.

## Why

With `CONFIG_NET_SEND_BUFSIZE=0` the commit gives each TCP connection

    TCP_IOB_BUFSIZE = (IOB_NBUFFERS - IOB_THROTTLE) * IOB_BUFSIZE / 8

of write buffer, but at least one MSS. `esp32s3-devkit:wifi` has
`IOB_NBUFFERS=100`, `IOB_THROTTLE=40`, `IOB_BUFSIZE=400`, so

    (100 - 40) * 400 / 8 = 3000 bytes  ≈ 2 segments of 1460 bytes.

A sender that may have only 3000 bytes in flight is window-limited:
3000 B / 14 ms (the ping RTT to the PC over this AP) ≈ 1.7 Mbit/s, which is
what we see. The rate also grows with the pool, as the formula says: with
an image of the same master base (the WireGuard test image, `wlan0`
path) and `IOB_NBUFFERS` 160 / 240 / 320 the measured TCP TX was
2.44 / 2.72 / 2.88 Mbit/s (limits 6000 / 10000 / 14000 bytes).

The commit fixes a real problem (one connection could take every IOB above
the throttle, which stalls loopback transfers), and its message says so.
The point of this report is only the size of the default on boards whose
pool is small: 1/8 of 60 buffers leaves a Wi-Fi link with two segments.

## Possible directions (for discussion, not a patch)

1. A larger floor than one MSS, e.g. `4 * MAX_TCP_MSS` or the receive
   window, so a single bulk sender on a small pool is not window-limited.
   It would still be bounded by the pool.
2. A larger share than 1/8 when the pool is small, or a share that counts
   the active connections.
3. Leave the code, and set `CONFIG_NET_SEND_BUFSIZE` in the Wi-Fi
   defconfigs that have small pools (esp32s3-devkit:wifi and its siblings),
   or say in the Kconfig help that 0 now means "1/8 of the pool".

What needs care with 1 and 2: the loopback case that 24457324fd fixed. Two
connections over `lo` must still find IOBs for the receiver.

## Not checked

- Only `esp32s3-devkit:wifi`, only TCP TX. Receive (`NET_RECV_BUFSIZE`) is
  limited by the same formula and was not measured separately.
- With 16384 bytes the rate (3.29) is still a little below 13.0.1 (3.5); the
  CPU is at 100 % there, so other changes between the two may play a part.
  Not bisected further.

## Reproduce

`scripts/kernel/build-esp32s3-plain.sh` (image) and
`scripts/kernel/esp32s3-tcp-bisect.py` (`bisect` and `ab` modes) in this
repository. The PC side is a Python byte counter; no iperf on the PC.
