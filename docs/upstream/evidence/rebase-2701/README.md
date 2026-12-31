# 2026-12-31: upstream の最新への rebase(`pr-2701/*`)

オーナーの問い「本家の最新に rebase するの、今では駄目なの」を受けて、出す前に 1 回だけやる予定だった rebase を今やりました。実機が手元にあるうちに、rebase 後の実機ログまで取り直すためです。

- 元: nuttx `cc6d5de3c5` / apps `ef381fa27` の上の `pr-2612s/*`。消さずにそのまま残しています。
- 先: nuttx `c00567aab3`(2026-12-31 時点の master、422 コミット先)/ apps `da8fe2368`(106 コミット先)の上の `pr-2701/*`。全部 `Signed-off-by:` と `Assisted-by:` つきで、fork に push 済みです。
- 本家(apache/*)には何も出していません。

## ブランチと SHA

| PR | ブランチ | コミット |
|---|---|---|
| PR-C | `pr-2701/crypto-chachapoly` | `5db5be654a` crypto/chachapoly: Place the 64-bit nonce in the last eight bytes.<br>`4e4748a2e2` crypto/testmngr: Add ChaCha20-Poly1305 and XChaCha20-Poly1305 KATs. |
| PR-K1 | `pr-2701/wireguard-driver`(PR-C の上) | `746d653506` crypto: Add a CRYPTO_SW_BLAKE2S library option. **(新規)**<br>`81e394bcca` drivers/net/netdev_upperhalf: Accept IP-only lower halves for WireGuard.<br>`7aa4b75a97` net/netdev: Add the WireGuard control ioctls.<br>`fadce2b109` drivers/net/wireguard: Add the WireGuard device.<br>`e4e47561ea` boards/sim: Add the sim:wireguard configuration.<br>`630c8150fe` Documentation: Add the WireGuard network device. |
| PR-D | `pr-2701/doc-system-wg`(PR-K1 の上) | `98b968fe32` Documentation: Add the system/wg command. |
| PR-N | `pr-2701/nxstyle-wg` | `4e980f70d6` tools/nxstyle: Skip the vendored X25519 in system/wg. |
| PR-K0 | `pr-2701/rtc-tick-fallback` | `ff61561868` sched/clock: Report the tick counter until the RTC is enabled. |
| PR-L | `pr-2701/esp32s3-usbserial-lowputc` | `24d860ff1e` arch/xtensa/esp32s3: Print low-level output on the USB-Serial/JTAG console. |
| PR-R | `pr-2701/netdev-default-router` | `600ab95513` net/netdev: Prefer a device with a default router in netdev_default(). |
| PR-A | apps `pr-2701/system-wg` | `df143f3ec` system/wg: Add a WireGuard configuration command.<br>`3d1b0560a` LICENSE: Add the STROBE X25519 used by system/wg. |

PR-N、PR-K0、PR-L、PR-R、PR-A は、内容を変えずに載せ替えただけです。

## upstream の変更に合わせて直したもの

この 422 コミットの間に、upstream で次の 2 つの大きな変更が入っていました。

### 1. `CONFIG_NET_LL_GUARDSIZE` と `d_llhdrlen` の削除(`c33c453645`)

リンク層ヘッダの長さを、デバイスごとの値ではなくリンクの種類から決めるようになりました。TUN(wg0 もこれ)はヘッダ 0 です。

- `net/netdev/netdev_register.c` で衝突しました。upstream が消した `llhdrlen = 0` の行は消し、こちらの `#if defined(CONFIG_NET_TUN) || defined(CONFIG_NET_WIREGUARD)` は残しました。
- ドライバ本体は `d_llhdrlen` を使っていなかったので、変更はありません。

### 2. ソフトウェア暗号をアルゴリズムごとに分けた(`0e6a2d3759`、`f83d546c73`)

以前は暗号のソースが全部いつもビルドされていましたが、ライブラリごとの選択肢に分かれました。

- `CRYPTO_CURVE25519` は無くなり、`CRYPTO_SW_CURVE25519` になった。
- `chachapoly.c` と `poly1305.c` は `CRYPTO_SW_CHACHAPOLY` のときだけビルドされる。
- `blake2s.c` は `CRYPTO_RANDOM_POOL` のときだけビルドされる。BLAKE2s だけを選ぶ方法は無い。

最初のビルドは、`chacha20poly1305_*` と `curve25519_generate_public` が見つからずリンクで落ちました。直したもの:

| どこ | 変更 |
|---|---|
| PR-K1 の新しい 1 コミット目 `746d653506` | `CRYPTO_SW_BLAKE2S` を追加し、`blake2s.c` をそれでビルドする。`CRYPTO_RANDOM_POOL` は `select CRYPTO_SW_BLAKE2S` するので、乱数プールを使う既存の設定は今までどおり。他のライブラリの分け方に合わせた |
| `net/Kconfig` の `NET_WIREGUARD` | `select CRYPTO_CURVE25519` をやめ、`CRYPTO_SW_BLAKE2S`、`CRYPTO_SW_CHACHAPOLY`、`CRYPTO_SW_CURVE25519` を `select` する |
| `wireguard.rst` | 上の 3 つが選ばれることを書いた |
| PR-C `crypto/testmngr.c` / `.h` | 新しい試験ベクタと試験関数を `#ifdef CONFIG_CRYPTO_SW_CHACHAPOLY` で囲んだ(`chachapoly.c` が常にビルドされるわけではなくなったため)。「chachapoly.c は常にビルドされる」というコメントを消し、コミットメッセージもそう直した |

そのため PR-K1 は 5 コミットから 6 コミットになりました。

### WireGuard の通り道に関わる upstream の変更(衝突はなし、試験で確認)

- `a914dc4bbe` UDP の送信バッファが空くのを待つ間も netdev のロックを持つ
- `dc6d429cb9` 誰も読まない UDP ソケットが IOB を使い切らないようにする
- `eef57141c8` `SO_BINDTODEVICE`
- `4e8f73ceff` キャリアの通知

wg0 は内部で UDP ソケットを使うので、下の sim 試験一式と実機で、動きが変わっていないことを確かめました。

## 検査結果

| 項目 | 結果 |
|---|---|
| `verify-pr-series.sh --require-signoff`(PR-C 2、PR-K1 6、PR-D 1、PR-N 1、PR-K0 1、PR-L 1、PR-R 1、apps 2) | **PASS**: series shape, per-commit patch checks, messages and sign-offs |
| sim:wireguard 先端のビルド(`EXTRAFLAGS=-Werror`) | **PASS**(警告 0) |
| `tools/refresh.sh sim:wireguard` | defconfig の差なし |
| sim 試験一式 `verify-sim-wg-suite.sh`(Linux の WireGuard 相手) | **PASS: complete sim suite**(runtime、ioctl、kat、negotiation、multipeer、replay、zeroize、keyfile-faults) |
| コミットごとのビルド(`-Wno-cpp -Werror`) | **9/9 PASS** |
| RISC-V BUILD_KERNEL `knetnsh64` + Linux の WireGuard | **PASS** |
| RISC-V `knetnsh64_smp`(4 CPU)+ Linux の WireGuard | **PASS** |
| RISC-V PROTECTED `pnsh64` | **5/5 PASS** |
| CMake/Ninja `sim:nsh` | **PASS** |
| 文書ビルド(`-W`) | upstream のリリースノート `NuttX-13.2.0.md` が toctree に無いという upstream 側の理由で FAIL。この系列の文書には警告なし |
| PR-C の修正前後(sim、`CRYPTO_SW_CHACHAPOLY`) | 修正後 `crypto test OK`、`chachapoly.c` だけ `c00567aab3` に戻すと `Failed chacha20poly1305 encrypt #1` |
| PR-K0 の Spresense 冷えた起動(本家の `spresense:wifi` + iS110B v1.0C、`ff61561868`) | **NSH まで起動**([spresense-k0-coldboot.log](spresense-k0-coldboot.log))。修正なしの側は、この土台では取り直していない(12-30 の `cc6d5de3c5` では止まった) |
| PR-L の ESP32-S3(USB コンソール、`24d860ff1e` を足したイメージ) | `/proc/mempool` の表がコンソールに出る。wg0 も同じイメージで ping 5/5([esp32s3-lowputc.log](esp32s3-lowputc.log)) |
| ESP32-S3 実機 | **トンネル確立、双方向 ping 5/5、wg0 が UP のまま 8.8.8.8 にも 5/5**。下記 |

### ESP32-S3 実機([esp32s3.log](esp32s3.log))

- ビルド: `pr-2701/doc-system-wg`(`98b968fe32`)の上に PR-R を載せた `b402b0e5e6`(中身は `600ab95513` と同じ)+ apps `pr-2701/system-wg`、`esp32s3-devkit:wifi` + `CONFIG_NET_WIREGUARD` + `CONFIG_SYSTEM_WG`。`-dirty` は、ボードのディレクトリに起動スクリプト(rcS)を足しているため。
- 相手: PC の WireGuard for Windows(同じ AP)。
- `uname`: `NuttX 13.2.0-RC0 b402b0e5e6-dirty`。
- 結果: 最新のハンドシェイクは 21 秒前、ボード → PC ping 5/5(平均 12 ms)、PC → ボード ping 5/5(平均 8 ms)。PR-R が入っているので、wg0 が UP でも 8.8.8.8 へ 5/5(PR-R が無い 12-31 朝のイメージでは 0/5 だった)。
- 時計は 2026 年で正しい(電源を切って RTC メモリを消した後、NTP で合わせた)。

## まだやっていないこと

- PR-K0 の修正なしの側の冷えた起動を、新しい土台で取り直すこと。修正前のログは [rtc-coldboot-2026-12-30](../rtc-coldboot-2026-12-30/README.md) のものを使う。
