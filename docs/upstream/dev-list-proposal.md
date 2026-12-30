# dev@nuttx.apache.org 投稿ドラフト（カーネル版）

Issue #3 用。PR を出す前に設計の合意を取るためのメール本文案。**これは草稿であり、投稿は本人が行う**
（役割分担: upstream への push / PR / dev@ 投稿は本人。実装・検証・文書はこのリポジトリ）。

**送る前に確認すること:**

- メンター (Alan Carvalho de Assis) に先に見てもらう
- 実測値・リンク・fork の公開状態が最新か（本文は fork が push 済みである前提のリンクを含む）
- 件名の `[DISCUSS]` プレフィックスが慣例か確認する
- 旧ドラフト（apps/netutils、FLAT 制約、単一ピア、Spresense 未通信）は履歴。**現行はカーネル版**
- 2026-12-30 更新: ioctl 番号(0x0049..0x004d、サイズなし)、実機検証(カーネル版で ESP32-S3 / Spresense)、性能の参考値、PR の順序(小さい独立した修正を先に)を反映

> 旧ドラフトからの変更点: 設計は「apps に置いた netdev」ではなく **`drivers/net/wireguard/` の
> カーネル内 netdev + ioctl クライアント**。旧ドラフトが相談していた FLAT 制約は、ソケットを
> カーネル所有にすることで解消済み。

---

## 件名

```
[DISCUSS] In-kernel WireGuard for NuttX: a NET_LL_TUN netdev + ioctl ABI
```

## 本文

```
Hi all,

I have an in-kernel WireGuard implementation for NuttX that I would like to
send upstream, and before opening PRs I would like to check the design with
the list -- mainly the ioctl ABI and the placement.

Short version: "wg0" is a NET_LL_TUN netdev in drivers/net/wireguard/. Its
"wire" is a UDP socket owned by the driver, serviced by a receive kernel
thread. It is configured at run time through a small, fixed-size ioctl ABI,
driven by a user-space "wg" command in apps/system/wg. The cryptography is
NuttX's own crypto/ (BLAKE2s, ChaCha20-Poly1305, Curve25519); only the
protocol state machine is ported, from wireguard-lwip (BSD-3-Clause).

(This supersedes an earlier apps/netutils/wireguard prototype of mine that
depended on psock_*() internals and only worked in FLAT builds. Moving the
device into the kernel is what resolved that restriction.)


## Placement and data path

wg0 registers as a lower-half netdev (NET_LL_TUN), modelled on the way a
driver owns its resources:

  TX: stack -> transmit() -> encrypt -> sendto() on the kernel UDP socket
  RX: a kernel thread blocks on the UDP socket -> decrypt -> ip_input()

The UDP socket and the RX thread are created in ifup() and torn down in
ifdown(), not at registration, so nothing is allocated until the interface
is brought up. Holding the socket in the kernel (as a struct socket) is what
makes this work in PROTECTED and KERNEL builds, where the earlier apps-side
approach could not. Precedent for a kernel driver that owns a socket and a
thread: net/rpmsg/rpmsgdrv.c.


## The ioctl ABI (the main design question)

Keys and peers are set at run time with five commands on an AF_INET socket:

  SIOCSWGIF  / SIOCGWGIF   - interface: private key, listen port, address, up/down
  SIOCSWGPEER / SIOCDWGPEER / SIOCGWGPEER - add-or-update / delete / enumerate a peer

The structures (include/nuttx/net/wireguard.h) are flat and pointer-free
(variable-length allowed-ips is a fixed-size array with a count), because in
PROTECTED/KERNEL builds the kernel reads and writes the caller's structure
directly and a pointer inside it could not be validated.

Two choices I would like feedback on:

  1. The numbers (0x0049..0x004d, after the CAN ones) are defined with
     _SIOC(), without a size, on purpose. net_ioctl_arglen() returns
     _IOC_SIZE(), so a sized number would make usrsock forward the call to
     its daemon, and on a usrsock board (Spresense + GS2200M) it would never
     reach wg0. With no size, usrsock passes it through and netdev_ioctl.c
     hands it to the device. This depends on the usrsock behaviour; is it
     acceptable, or is there a better way to keep a local-device ioctl
     local?

  2. The private key is write-only: SIOCGWGIF never returns it (there is no
     uid in NuttX, so "return it" means "return it to every task"). The "wg"
     command keeps the private key in the wg(8)-format config file as the
     source of truth. Is a write-only key acceptable, or is a
     Kconfig-gated read-back wanted for debugging?

Is a fixed-size ioctl ABI the right shape here, or would the list prefer
something closer to a netlink-style interface for future extension (IPv6,
more peers)?


## A crypto/ bug found on the way

Bringing this up against a Linux kernel WireGuard peer surfaced a bug in
crypto/chachapoly.c: the u64-counter ChaCha20-Poly1305 nonce is placed in
the wrong bytes (0..7 instead of 4..11, RFC 8439 / WireGuard). Counter 0
matches, so a handshake completes and every transport-data packet after the
first fails to decrypt. There is no in-tree caller today, so it had never
been exercised. I will send this as a small crypto: patch (with a KAT for
crypto/testmngr.c) before the WireGuard patches, since they depend on it.


## Verification

  - sim, against a Linux kernel WireGuard peer: handshake, tunnelled ping,
    saveconf/setconf round-trip, on-device genkey, and negative paths
    (a replayed packet does not move the peer endpoint; an initiation flood
    past the load threshold draws cookie replies).
  - Real kernel builds in QEMU: rv-virt:knetnsh64 and knetnsh64_smp
    (BUILD_KERNEL + virtio-net), a full bidirectional tunnel to Linux kernel
    WireGuard, with the "wg" command loaded as a separate ELF across the
    syscall boundary; rv-virt:pnsh64 (BUILD_PROTECTED).
  - Real hardware, the in-kernel driver: ESP32-S3 DevKit (esp32s3-devkit:wifi,
    native Wi-Fi) and Spresense with the iS110B Wi-Fi add-on
    (spresense:wifi, usrsock), both against WireGuard for Windows over a
    home access point: handshakes, pings both ways, and about 35 minutes
    of continuous traffic on each board without a reboot or a growing heap;
    on the ESP32-S3 also the tunnel coming back after a Wi-Fi drop.

Rough figures from one ESP32-S3, one access point and one PC (they describe
that set-up, nothing more): with CONFIG_NET_SEND_BUFSIZE=16384, TCP from the
board was 2.95 Mbit/s on wlan0 and 1.59 Mbit/s through wg0, the CPU being
busy in both cases. ChaCha20-Poly1305 itself takes about 370 us per
1420-byte packet there, so most of the extra cost is elsewhere in the path,
which I would like to look at after the merge.

Two things I found on the way, which I will report separately: on current
master the default per-connection TCP send buffer (#22089) is 3000 bytes on
that board, which caps TCP at about 1.7 Mbit/s with or without WireGuard;
and on a usrsock board application sockets go to the daemon, so there only
kernel-answered traffic such as ICMP uses wg0 (documented in the driver's
page).

IPv6 is not supported yet.


## PR plan

If the design is acceptable I will split it as CONTRIBUTING suggests, small
independent pieces first:

  1. crypto: the ChaCha20-Poly1305 nonce fix (+ KAT), on its own.
  2. tools/nxstyle: skip the vendored X25519 file of the wg command.
  3. drivers/net/wireguard: the device, the ioctl ABI, the protocol core, a
     sim config, and Documentation.
  4. apps/system/wg: the ioctl client, with its Documentation page in a
     separate nuttx PR.

Not part of WireGuard but found while testing it, and sent on their own: a
Spresense cold-boot hang on current master (sched/clock with
CXD56_RTC_LATEINIT) and missing low-level output on the ESP32-S3
USB-Serial/JTAG console.

Design write-up, ABI header, and the verification matrix: [1]

Thanks for any feedback.

[1] <repository / doc URLs once public>
```

---

## 補足: 想定される質問と答え

| 質問 | 答え |
|---|---|
| なぜ `drivers/net/` なのか（旧案は apps） | カーネルが UDP ソケットと RX スレッドを所有することで PROTECTED/KERNEL でも動く。FLAT 専用だった旧 apps 版の制約を解消 |
| ioctl が usrsock に横取りされないか | 番号(0x0049..0x004d)を `_SIOC()` でサイズなしにしてある。`net_ioctl_arglen()` が 0 を返すので usrsock は素通しし、wg0 に届く。Spresense の実機で確認済み |
| 秘密鍵の扱い | write-only。`SIOCGWGIF` は返さない。正本は `wg(8)` 形式の設定ファイル。デバッグ用の読み戻しは Kconfig ゲートにするか要相談 |
| ABI は固定長 ioctl でよいか | 相談点。将来の IPv6・ピア増を見据えると netlink 風の是非も含めて意見を求める |
| crypto は | NuttX 純正 `crypto/`。プロトコル本体のみ wireguard-lwip(BSD-3-Clause)由来。ユーザー空間の offline genkey/pubkey に MIT の X25519 を1ファイル同梱 |
| IPv6 は | 未対応(現状 IPv4) |
| 検証は | sim + rv-virt:knetnsh64(BUILD_KERNEL)/ pnsh64(PROTECTED)を Linux カーネル WireGuard 相手に。実機はカーネル版で ESP32-S3 と Spresense(WireGuard for Windows 相手、各 35 分前後の連続運転。Wi-Fi 切断からの復帰は ESP32-S3 だけ)。詳細は [verification-matrix.md](verification-matrix.md)、[soak-2026-12-30](../measurements/soak-2026-12-30/README.md) |
| 性能は | ESP32-S3 1 台・AP 1 台・PC 1 台での参考値だけ。TCP は送信バッファ 16384 で wlan0 2.95 / wg0 1.59 Mbit/s、どちらも CPU 100%。暗号は 1 パケット 370 µs で、残りの差は暗号以外。[esp32s3-wg-perf-2026-12](../measurements/esp32s3-wg-perf-2026-12/README.md) |
