# 提出チェックリスト(2026-10-10、2026-10-12 追記)

> **2026-10-12:** 公式ルール(CONTRIBUTING.md、Documentation/contributing/、CI の workflow)を
> 最新の upstream で読み直し、照合した結果を **§6 「公式ルールとの照合 (2026-10-12)」** にまとめた。
> §3 (a) の署名コマンドと §3 (e) の PR 本文は §6 が新しい(依存の書き方、件名の形、
> `Assisted-by:` の文面、sim:wireguard の CI 失敗)。§1〜§5 は 10/10 時点の記録として残す。

[merge-strategy.md](merge-strategy.md) §2 の分割と §3 の H2〜H5・H7 を実施した結果と、
**本人の手作業として残っているものだけ**をまとめた。手順はそのまま貼って実行できる形にしてある。

- ブランチはすべて**ローカルのみ**。fork への push、PR、dev@ 投稿はまだ何もしていない
- 公開済みの `origin/wireguard-crypto` / `wireguard-driver` / `wireguard-wg` と、候補ブランチ
  `rebase/wireguard-driver-20261007` / `rebase/wireguard-wg-20261007` は**触っていない**
- 新しいコミットには **`Signed-off-by:` も `Assisted-by:` も付いていない**(CONTRIBUTING 1.5:
  AI は署名しない。`Assisted-by:` の文面は本人が決める)。§3 (a) の 1 コマンドで両方付く
- 作者(Author)は候補と同じ `satoru akita <wwlap24@gmail.com>`。コミッターはこの PC の git 設定

## 0. 他の PC で作業を続ける

2026-10-12 から、提出用のブランチは fork にも置いてある(**署名前**。署名するとコミットが書き換わるので、そのときは同じ名前に `--force-with-lease` で push し直す)。

| fork | ブランチ |
|---|---|
| [wwlapaki310/nuttx](https://github.com/wwlapaki310/nuttx) | `pr-latest/crypto-chachapoly` / `pr-latest/nxstyle-wg` / `pr-latest/wireguard-driver` / `pr-latest/doc-system-wg`(退避用 `bak/pr-latest-20261010/*`) |
| [wwlapaki310/nuttx-apps](https://github.com/wwlapaki310/nuttx-apps) | `pr-latest/system-wg`(退避用 `bak/pr-latest-20261010/system-wg`、`bak/pr-latest-20261012/system-wg`、`bak/pr-latest-20261012b/system-wg`) |

```bash
# 3 つを同じ親フォルダに並べる(管理用のスクリプトはこの並びを前提にしている)
git clone https://github.com/wwlapaki310/gsoc2026-nuttx-wireguard.git
git clone https://github.com/wwlapaki310/nuttx.git
git clone https://github.com/wwlapaki310/nuttx-apps.git
git -C nuttx remote add upstream https://github.com/apache/nuttx.git
git -C nuttx-apps remote add upstream https://github.com/apache/nuttx-apps.git
git -C nuttx fetch origin 'refs/heads/pr-latest/*:refs/heads/pr-latest/*' 'refs/heads/bak/*:refs/heads/bak/*'
git -C nuttx-apps fetch origin 'refs/heads/pr-latest/*:refs/heads/pr-latest/*' 'refs/heads/bak/*:refs/heads/bak/*'
git -C nuttx fetch upstream && git -C nuttx-apps fetch upstream
```

- **Windows で Docker にソースを渡すとき**は、改行を LF のままにする。`core.autocrlf=true` のまま取り出すと、ビルドが `bash
` で止まる。作業用のツリーを `git worktree add` で作ったら、`git -c core.autocrlf=false -c core.eol=lf checkout-index -a -f` で取り出し直す
- **鍵**(`%USERPROFILE%\stackchan-wg\`)、**Wi-Fi の情報**、**デモ用のファームウェア**(`%USERPROFILE%\stackchan-build\`)はリポジトリに入っていない。新しい PC では、`scripts/stackchan/wg_setup.py` を初めて動かしたときに鍵が新しく作られる。その場合は、ボード側の設定もやり直す
- Docker のイメージは、管理用リポジトリの `Dockerfile` から作る(`README.md` の手順)。ESP32-S3 の PROTECTED 版用のブートローダーを作るには、ESP-IDF の Python の部品(`tools/requirements/requirements.core.txt`)と `IDF_COMPONENT_MANAGER=0` が要る

## 1. ブランチと PR の対応

2 系統ある。**中身は同じ**で、載っている upstream だけが違う(`git range-diff` で全コミット `=`。
違うのは文書 2 コミットのパスだけ。§1.3)。

### 1.1 `pr/*` — 候補と同じ base(nuttx `20f3b65937` / apps `ebf379ffe2`)

検証(§2)はすべてこの系統の SHA で行った。

| PR | リポジトリ | ブランチ | コミット | 依存 |
|---|---|---|---|---|
| PR-C | nuttx | `pr/crypto-chachapoly` | `21aa61fd41` crypto/chachapoly: place the 64-bit nonce in the last eight bytes<br>`2f8d4526d9` crypto/testmngr: add ChaCha20-Poly1305 and XChaCha20-Poly1305 KATs | なし |
| PR-N | nuttx | `pr/nxstyle-wg` | `4bd8b4a296` tools/nxstyle: skip the vendored X25519 in system/wg | なし |
| PR-K1 | nuttx | `pr/wireguard-driver`(`pr/crypto-chachapoly` の上) | `9eb9bd3210` net: fix nxstyle issues in netdev_upperhalf.c and netdev_register.c<br>`55ea972ee7` drivers/net/netdev_upperhalf: accept IP-only lower halves for WireGuard<br>`1b5b8b8019` net/netdev: add the WireGuard control ioctls<br>`556cb3aa7b` drivers/net/wireguard: add the WireGuard device(+ `LICENSE`)<br>`6dcf148a8c` boards/sim: add the sim:wireguard configuration<br>`5ba13e4296` Documentation: add the WireGuard network device | PR-C |
| PR-D | nuttx | `pr/doc-system-wg`(`pr/wireguard-driver` の上) | `af389024d2` Documentation: add the system/wg command | PR-K1 |
| PR-A | nuttx-apps | `pr/system-wg` | `5a443e4d3` system/wg: add a WireGuard configuration command<br>`efa4c0bf0` LICENSE: add the STROBE X25519 used by system/wg | PR-K1・PR-N |

### 1.2 `pr-latest/*` — 2026-10-10 の upstream 先端(nuttx `0916f1a561` / apps `da92a492b`)

> **2026-10-12 更新:** `pr-latest/*` は 10/11 の upstream 先端(nuttx `4bc1ab2fd7` / apps
> `74df79a53`)に載せ替え、件名を公式の形に直し、sim:wireguard の defconfig を正規形にした。
> **下の表の SHA は旧版**(`bak/pr-latest-20261010/*` として残してある)。現行の SHA は §6.1。

10/07 以降 upstream は nuttx 201・apps 13 コミット進んでいた。§1.1 を載せ替えたもの(試行)。

| PR | ブランチ | 先端 |
|---|---|---|
| PR-C | `pr-latest/crypto-chachapoly` | `18ece1fced`(`bfaa93b62c` → `18ece1fced`) |
| PR-N | `pr-latest/nxstyle-wg` | `8f294bbbd9` |
| PR-K1 | `pr-latest/wireguard-driver` | `bf6cd96143`(6 コミット `ae1a06fea4` … `bf6cd96143`) |
| PR-D | `pr-latest/doc-system-wg` | `60ad561a9e` |
| PR-A | apps `pr-latest/system-wg` | `304f6255c`(`fc302caad` → `304f6255c`) |

### 1.3 載せ替えで分かったこと

- **upstream `f6ecf80ebb`(10/08)で文書の構成が変わった。** `Documentation/components/` が
  `Documentation/os/` に移動した。`pr-latest/*` では次の 3 か所を追従させてある(コード側は競合なし):
  - `Documentation/os/drivers/special/net/wireguard.rst`(旧 `components/drivers/special/net/`)
  - 同じディレクトリの `index.rst` への 1 行
  - `applications/system/wg/index.rst` からのリンク `:doc:` を `/os/drivers/special/net/wireguard` に
- `tools/nxstyle.c` は upstream `7b58ee84fe` が `g_white_prefix[]` に追記していたが、本シリーズは
  `g_white_files[]` なので競合しない
- **どちらの系統で出すか**は本人が決める。提出直前にもう一度 upstream が動くので、
  §3 (a) の前に `git rebase` し直すのが前提(§5 の「rebase は出す直前に 1 回」)。`pr-latest/*` を
  起点にすれば、その rebase は文書パスの対応が済んだ状態から始められる

### 1.4 候補との差分(コードは何も落ちていない)

`git diff` で確認した。分割後の木と候補の木の差は次だけ。

| 差分 | 理由 |
|---|---|
| nuttx `LICENSE` +35 行 | H2。`drivers/net/wireguard/wg_noise.[ch]`(BSD-3-Clause, Daniel Hope)を既存エントリの書式で末尾に追記。ファイル見出しが BSD なのはこの 2 つだけ(`wireguard.c` などは Apache-2.0 見出しで、wireguard-lwip の記述もない) |
| apps `LICENSE` +28 行 | H3。`system/wg/wg_x25519.[ch]` の STROBE MIT を既存エントリの書式で追記 |
| `Documentation/applications/system/wg/index.rst` 見出し線 | 候補は表題 35 文字に対して上下線が 33 文字。docutils が `Title overline too short` を出す = NuttX の文書 CI(`sphinx -W`)で落ちる。35 文字に直した |
| `wireguard.rst` の 1 行(PR-K1 のみ) | `:doc:` で wg コマンドの文書を指していた。PR-D が無い状態では `-W` で落ちるので、PR-K1 では文字だけにし、PR-D でリンクに戻す。PR-D まで重ねた木は候補と同じ |
| `system/wg/wg_x25519.c` +12 行(PR-A) | 候補は CI と同じ `EXTRAFLAGS="-Wno-cpp -Werror"` でビルドが落ちる(`-Wundef` の `X25519_SUPPORT_VERIFY`、GCC の `-Wstringop-overread` 誤検知)。適応ブロックに `#define X25519_SUPPORT_VERIFY 0`(従来と同じ動作)と GCC 11 以降限定の pragma を足した。STROBE 由来の本体は 1 文字も変えていない |

`tools/nxstyle.c` は PR-N にだけあり、PR-K1 側には無い(候補の driver コミットからの移動)。

## 2. 検査結果

すべて Docker(`ubuntu:24.04`、gcc 13.3、kconfig-frontends、ローカル clone を mount して中で
`git clone --shared`)で実行。ネットワークは proxy なし。

### 2.1 書式(checkpatch / nxstyle)

`scripts/kernel/verify-pr-series.sh`(H7 で書き直し。§4)で、**各コミットを 1 つずつ checkout して**
`tools/checkpatch.sh -c -u -g HEAD~1..HEAD` と、メッセージ検査 `-m`(署名だけ仮の行を足して検査)を実行。

| 系統 | 結果 |
|---|---|
| `pr/*` 全 12 コミット(nuttx 10・apps 2) | **全コミット `All checks pass`**(パッチ・メッセージとも) |
| `pr-latest/*` 全 12 コミット | 同上 |
| `--require-signoff` | 期待どおり全コミット `Missing Signed-off-by` で FAIL(署名後に再実行する。§3 (a)) |
| apps を base の nxstyle で検査 | 期待どおり `wg_x25519.c` で FAIL。PR-A は PR-N のマージが前提であることの確認 |

nxstyle を直接、触ったすべての `.c` / `.h`(nuttx 16 ファイル、apps 3 ファイル)に各ブランチ先端で
実行して全件エラーなし。修正が必要な書式の問題は見つからなかった。

### 2.2 コミットごとのビルド(CONTRIBUTING 1.7.5)

sim、CI と同じ `EXTRAFLAGS="-Wno-cpp -Werror"`。nuttx 側は apps を upstream base(`ebf379ffe2`、
system/wg なし)にして、PR-K1 の CI と同じ条件にした。

| コミット | 構成 | 結果 |
|---|---|---|
| `21aa61fd41` | sim:nsh + CRYPTO + ALGTEST | PASS(警告 0) |
| `2f8d4526d9` | 同上 | PASS、起動して `crypto test OK`(driver なし。`verify-crypto-prerequisite.py`) |
| `9eb9bd3210` `55ea972ee7` `1b5b8b8019` | sim:wireguard の defconfig(この時点では `NET_WIREGUARD` が無いので落ちる) | PASS(警告 0) |
| `556cb3aa7b` `6dcf148a8c` `5ba13e4296` | sim:wireguard | PASS(警告 0)、`wg0` が登録される(`verify-driver-prerequisite.py`) |
| apps `5a443e4d3` `efa4c0bf0` | sim:wireguard(nuttx `5ba13e4296`) | PASS(警告 0) |
| 参考: apps 候補 `f8f1d453e` | 同上 | **FAIL**(§1.4 の 2 警告。修正の根拠) |

PR-C の修正前後(PR 本文用): `2f8d4526d9` の KAT を修正前の `chachapoly.c` で動かすと
`test_chacha20poly1305: ERROR: Failed chacha20poly1305 encrypt #1` / `crypto test failed`、
修正後は `crypto test OK`。counter 0 は一致し 1 から落ちる、という説明どおり。

文書: `pr-latest/doc-system-wg`(`60ad561a9e`)と `pr-latest/wireguard-driver`(`bf6cd96143`)で
upstream の文書 CI と同じ `pipenv sync && make html`(`-W`、python 3.10)が PASS。

### 2.3 先端での一式(G4)

nuttx `5ba13e4296`(PR-K1 先端。PR-D 先端 `af389024d2` とコードは同じ)+ apps `efa4c0bf0`。

| 項目 | 結果 |
|---|---|
| sim:wireguard ビルド(`./tools/configure.sh sim:wireguard`) | PASS(警告 0) |
| sim 一式 `verify-sim-wg-suite.sh`(T1 runtime, ioctl 負例, KAT, negotiation 負例, multipeer, replay/cookie/fuzz, zeroize+自然 rekey, keyfile faults, publisher 11 ケース) | **全 PASS**(369 秒)。相手は Linux カーネルの WireGuard |
| CMake/Ninja(`build-cmake-wg.sh sim:nsh`) | PASS。`wireguard.c.o` `wg_crypto.c.o` `wg_noise.c.o` `wg_tai64n.c.o` `wg_main.c.o` を確認 |
| BUILD_KERNEL `rv-virt:knetnsh64`(1 CPU) | ビルド PASS、`verify-knetnsh-wg.sh` PASS(両方向のトンネル、flood と再設定と down/up の後に復旧) |
| BUILD_KERNEL `rv-virt:knetnsh64_smp`(4 CPU) | 同上 PASS |
| BUILD_PROTECTED `rv-virt:pnsh64`(`build-pnsh-wg.sh` + `verify-pnsh-wg.sh`) | ビルド PASS。実行はこの時点では**間欠的に FAIL**。原因は `wg` のスタック不足で、PR-A で直した(下記) |

`pr-latest/*` でも、全 12 コミットの `-Werror` コミット別ビルド、sim:wireguard ビルド、sim 一式、
CMake がすべて PASS(nuttx `bf6cd96143` + apps `304f6255c`)。BUILD_KERNEL/PROTECTED は
`pr-latest/*` では回していない。

**BUILD_PROTECTED の間欠障害(分割とは無関係)— 原因が分かり、直した(2026-10-12):**
同じイメージで `verify-pnsh-wg.sh` を繰り返すと、`pr/*` で 8 回中 2 回、**分割前の候補
(`33856be818` + `f8f1d453e`)でも 9 回中 1 回**、`wg` の設定中に落ちていた
(`FAIL: the guest faulted while configuring wg0 across the MPU boundary`)。最初の例外は
ユーザー空間の `nxsem_wait`(`libs/libc/semaphore/sem_wait.c:141`、task `wg`)で、読もうとした番地が
でたらめ(`MTVAL` 0x1a3efe など)。

原因は **`wg` コマンドのタスクのスタックあふれ**([evidence/protected-fault-2026-10-12.md](evidence/protected-fault-2026-10-12.md))。
PROTECTED ビルドではシステムコールが呼び出し側の user スタックの上で動くので、4096 バイトの `wg` のスタックに、
コマンド自身、システムコールのトラップフレーム、ドライバの ioctl の経路(秘密鍵か peer を設定するときは
X25519 のスカラー倍算)、その最中に入った割り込みのフレームが同時に乗る。合計は約 4.3 KB で、スタックの
一番下にある TLS ブロックまであふれる。割り込みがちょうど一番深いところで入ったときだけ起きるので、間欠的だった。

**修正:** `SYSTEM_WG_STACKSIZE` の既定値を `BUILD_PROTECTED` のとき 6144 にした(`system/wg/Kconfig`、
help を含めて 9 行)。PR-A のコミットに含めた(apps `pr-latest/system-wg` = `90a390e0e` + `3a54cc458`、§6.2)。
`rv-virt:pnsh64`(QEMU)の結果:修正前は 10 回中 9 回・7 回・7 回 FAIL、修正後は **20 回中 20 回 PASS**
(`verify-pnsh-wg.sh` 全体。`EXCEPTION`/`PANIC`/`_assert` なし)。**実機では未確認**(§2.4)。

### 2.4 やっていないこと

- **実機(G5)**: ESP32-S3 は 2026-10-12 に `pr-latest/*`(nuttx `237b6e538e` / apps `fc640afc4`)の FLAT ビルドで取得済み([evidence/esp32s3-pr-latest-2026-10-12.md](evidence/esp32s3-pr-latest-2026-10-12.md))。Spresense は未取得。BUILD_PROTECTED / BUILD_KERNEL は実機で未確認。この ESP32-S3 の実行の apps は `fc640afc4`(§2.3 の Kconfig の修正の前)だが、FLAT ビルドの既定値は 4096 のままなので、結果は変わらない
- **ESP32-S3 での BUILD_PROTECTED の実機確認(試したが、できなかった)**:ビルドは通る。しかし CoreS3 は bootloader を使う(legacy)形式のイメージを、FLAT でも起動しない。2023 年の prebuilt bootloader でも、木からビルドした bootloader(IDF v5.1-dev。IDF の python requirements と `IDF_COMPONENT_MANAGER=0` が要る)でも同じ。UART0 が外に出ていないので起動ログが読めない。WireGuard とは関係しない。確かめるには UART0 が出ている DevKitC が要る
- macOS(Darwin)の sim ビルドは CI にあるが試せていない。clang の `-Werror` で新しい警告が出る可能性は残る
- 署名後の SHA での再検査。署名はメッセージしか変えないので木は同じだが、G4 は「提出する SHA で」なので、
  §3 (a) の後に少なくとも `verify-pr-series.sh --require-signoff` と sim:wireguard ビルドは回し直す

## 3. 本人の手作業

### (a) `Assisted-by:` を決めて全コミットに署名する

CONTRIBUTING 1.5 の順序は「`Assisted-by:` が署名の上」。`git commit -s` は署名を先に置くので、
2 つとも `--trailer` で順に付ける。**これまでの記録には Claude Code と Codex の両方が出てくるので、
実際に使ったものを本人が確定して書く**(書式は `AGENT_NAME:MODEL_VERSION [TOOL...]`。1 行に
収まらなければ `Assisted-by:` を 2 行にする)。

```bash
# 2 つのリポジトリで共通に使う
AB='Assisted-by: <AGENT_NAME>:<MODEL_VERSION>'      # ← 本人が書く
SOB='Signed-off-by: satoru akita <wwlap24@gmail.com>' # ← 9/29 の署名と同じ名義。変えるならここ
SIGN="git commit --amend --no-edit --trailer \"$AB\" --trailer \"$SOB\""
```

以下は `pr/*` の場合。`pr-latest/*` で出すなら、ブランチ名と base を読み替える
(nuttx の base は `0916f1a561`、apps は `da92a492b`)。

```bash
cd /c/Users/0000400096/workspaces/nuttx
git status --short            # 空であること
# PR-C / PR-K1 / PR-D は積み重なっているので、一番上で 1 回やれば --update-refs で 3 本とも書き換わる
git switch pr/doc-system-wg
git rebase --update-refs --exec "$SIGN" 20f3b65937
git switch pr/nxstyle-wg
git rebase --exec "$SIGN" 20f3b65937
git switch master

cd /c/Users/0000400096/workspaces/nuttx-apps
git switch pr/system-wg
git rebase --exec "$SIGN" ebf379ffe2
git switch master
```

確認(中身が変わっていないこと、署名と順序):

```bash
cd /c/Users/0000400096/workspaces/nuttx
git range-diff 20f3b65937..5ba13e4296 20f3b65937..pr/wireguard-driver   # 全部 '!' でメッセージだけ差
git diff --stat af389024d2 pr/doc-system-wg                              # 空
git log --format='%h %(trailers:key=Assisted-by,key=Signed-off-by,separator=%x20|%x20)' 20f3b65937..pr/doc-system-wg
```

署名後の形式検査(Docker の中で。`/opt/nuttx` と `/opt/apps` は 2.1 と同じ clone。`--tools` は
`pr/nxstyle-wg` を checkout した別の作業木):

```bash
verify-pr-series.sh --require-signoff --tools /opt/tools \
  /opt/nuttx:20f3b65937..pr/crypto-chachapoly=2 \
  /opt/nuttx:20f3b65937..pr/nxstyle-wg=1 \
  /opt/nuttx:pr/crypto-chachapoly..pr/wireguard-driver=6 \
  /opt/nuttx:pr/wireguard-driver..pr/doc-system-wg=1 \
  /opt/apps:ebf379ffe2..pr/system-wg=2
```

### (b) 実機ログ(G5)

CONTRIBUTING 1.7.2:コード変更の PR には**実機 1 台以上のビルド・実行ログが必須**。QEMU/sim は数えない。
**提出する SHA(署名後の SHA)でビルドしたイメージ**で取る。

| 機器 | PR | 取るもの |
|---|---|---|
| ESP32-S3(native Wi-Fi) | PR-K1, PR-A(PR-C も兼ねてよい) | 下の一式 |
| Spresense(GS2200M / usrsock、FLAT) | PR-K1, PR-A | 下の一式。master では cxd56 の `RTC_HIRES` 起動回帰(#9)があるので `docs/upstream/patches/cxd56-rtc-hires-boot.patch` を当てて作る。**当てたことを PR 本文に書く**(その修正は提出物に含めない) |
| どちらか 1 台 | PR-C | `CONFIG_CRYPTO_ALGTEST=y` で起動ログの `crypto test OK` |

一式(NSH のコピー):

1. ビルドした SHA:`git -C nuttx log -1 --format=%H` と apps 側の同じもの(ログの先頭に書く)
2. 起動ログの先頭と `uname -a`
3. `ifconfig wg0`
4. `wg show`(公開鍵・endpoint・handshake・転送量が出る。秘密鍵は出ない)
5. 機器 → 相手、相手 → 機器の両方向の `ping`(トンネルアドレスで)
6. `wg down` → `wg up` 後にもう一度 `ping`(任意。あると強い)

**絶対に貼らないもの:**

- `.config`(Wi-Fi の SSID/パスフレーズを焼き込んだ構成では、そのまま入っている)
- 秘密鍵・PSK:`wg genkey` の出力、`wg showconf` の出力(**秘密鍵を含む**)、`wg0.conf` の中身、
  `wg set private-key ...` を打った行
- Wi-Fi の認証情報、`wapi` の psk を打った行、相手側 `wg show` の `private key` 行
- 自宅・社内の外部 IP アドレス(endpoint が公開アドレスなら伏せる)

貼る前に確認:

```bash
grep -nE '[A-Za-z0-9+/]{43}=' log.txt   # 出たら公開鍵か確認。秘密鍵・PSK なら消す
grep -niE 'psk|pass|private' log.txt
```

### (c) dev@ への投稿(G1)

1. [dev-list-proposal.md](dev-list-proposal.md) の「送る前に確認すること」を済ませる
   (メンターに先に見てもらう。本文のリンクは fork push 後の URL にする → (d) の後)
2. 聞く論点に次を入れる(merge-strategy §4 G1):コミット `55ea972ee7`(NET_LL_TUN を
   `CONFIG_NET_WIREGUARD` で囲った)を一般の `NET_LL_TUN` 向けにすべきか/ioctl 番号
   `0x0046..0x004a`/#14 の時刻の扱い
3. 件名 `[DISCUSS] In-kernel WireGuard for NuttX: a NET_LL_TUN netdev + ioctl ABI` で
   dev@nuttx.apache.org に送る
4. **1 週間待つ**。返信で設計が変わったら分割を作り直す(このチェックリストの SHA は無効になる)

PR-C と PR-N は dev@ を待たずに出してよい(merge-strategy §5)。

### (d) fork への push

公開済みの `wireguard-*` は上書きしない。PR ごとに新しい名前で push する。

```bash
cd /c/Users/0000400096/workspaces/nuttx
git push origin pr/crypto-chachapoly:wg-pr-crypto-chachapoly
git push origin pr/nxstyle-wg:wg-pr-nxstyle
git push origin pr/wireguard-driver:wg-pr-driver
git push origin pr/doc-system-wg:wg-pr-doc-system-wg

cd /c/Users/0000400096/workspaces/nuttx-apps
git push origin pr/system-wg:wg-pr-system-wg
```

(`pr-latest/*` で出すならローカル側の名前を読み替える。リモート側の名前は同じでよい)

### (e) PR を出す(依存の順)

本文は [pr-drafts.md](pr-drafts.md) と [chachapoly-nonce-draft.md](chachapoly-nonce-draft.md) から作る。
**PR テンプレート(CONTRIBUTING 2.3)の全項目を埋める**こと。下では本文をファイルに切り出して
`--body-file` で渡す。`$TMP` は任意の作業ディレクトリ。

PR-K1 は PR-C の上に積んであるので、PR-C がマージされるまで K1 の差分には crypto の 2 コミットも
見える。**K1 は PR-C のマージ後に、upstream に rebase してから出す**(順序は merge-strategy §5)。

```bash
# 1. PR-C(最初。単独)
gh pr create -R apache/nuttx -B master -H wwlapaki310:wg-pr-crypto-chachapoly \
  -t 'crypto: fix ChaCha20-Poly1305 nonce layout' \
  --body-file "$TMP/pr-c.md"       # chachapoly-nonce-draft.md の Symptom/Cause/Fix + §2.2 の修正前後ログ + 実機の crypto test OK

# 2. PR-N(PR-C と並行可)
gh pr create -R apache/nuttx -B master -H wwlapaki310:wg-pr-nxstyle \
  -t 'tools/nxstyle: skip the vendored X25519 in system/wg' \
  --body-file "$TMP/pr-n.md"       # 下の「PR-N 本文」

# --- dev@ の 1 週間(c)と PR-C のマージを待つ ---
# PR-C マージ後: pr/wireguard-driver を upstream/master に rebase、署名を確認、再 push(-f はこのブランチだけ)

# 3. PR-K1
gh pr create -R apache/nuttx -B master -H wwlapaki310:wg-pr-driver \
  -t 'drivers/net: add a WireGuard virtual network device' \
  --body-file "$TMP/pr-k1.md"      # pr-drafts.md の「PR-K1」節 + 1.7.9 の例外 + "Depends on #<PR-C>" + 実機ログ

# --- PR-K1 と PR-N のマージを待つ ---

# 4. PR-A と PR-D(対で出し、互いにリンクする)
gh pr create -R apache/nuttx-apps -B master -H wwlapaki310:wg-pr-system-wg \
  -t 'system/wg: add a WireGuard configuration command' \
  --body-file "$TMP/pr-a.md"       # pr-drafts.md の「PR-A1」節 + "Depends on apache/nuttx#<K1>, #<N>" + 実機ログ
gh pr create -R apache/nuttx -B master -H wwlapaki310:wg-pr-doc-system-wg \
  -t 'Documentation: add the system/wg command' \
  --body-file "$TMP/pr-d.md"       # 下の「PR-D 本文」+ PR-A へのリンク
```

PR-D も PR-K1 の上に積んである。K1 のマージ後に upstream へ rebase してから出す。

**PR-N 本文(下書き):**

```
## Summary

apps/system/wg (apache/nuttx-apps PR to follow) carries an X25519
implementation taken from the STROBE project under the MIT license. Its
algorithm body keeps the upstream formatting so it can still be diffed
against the STROBE source. This adds wg_x25519.c and wg_x25519.h to
g_white_files[], as is done for other vendored sources, so that the
nuttx-apps style check accepts them.

## Impact

tools/nxstyle only. No effect on any build.

## Testing

nxstyle on apps system/wg/wg_x25519.c fails before this change and passes
after it; tools/nxstyle.c itself passes checkpatch.
```

**PR-D 本文(下書き):**

```
## Summary

Documentation for the wg command added by apache/nuttx-apps#<PR-A>: its
configuration, subcommands, how it keeps the private key in the
configuration file, and an example session. Links it from the WireGuard
device page added by #<K1>.

## Impact

Documentation only.

## Testing

make html (sphinx -W) passes.
```

## 4. `verify-pr-series.sh`(H7)

`scripts/kernel/verify-pr-series.sh` は PR ごとに `<tree>:<base>..<tip>=<コミット数>` を引数で受け取る形にした。
各コミットを checkout して 1 つずつ検査する(旧版は先端の木で範囲全体を 1 回だけ見ていた)。
nuttx の木はそれぞれ自分の `checkpatch.sh` で検査する(nxstyle はビルドした木の TOPDIR を
埋め込むので、別の木の nuttx ファイルを「リポジトリ外」として落とす)。apps は `--tools` の nuttx を使う。
使い方はスクリプト冒頭のコメント。

## 5. 判断が要るもの(merge-strategy §6 に追加)

1. `pr/*` と `pr-latest/*` のどちらから出すか(§1.3)
2. コミット 1 の題を `net: fix nxstyle issues in netdev_upperhalf.c and netdev_register.c` にした
   (merge-strategy では upperhalf だけ。`netdev_register.c` にも整形だけの差分があり、これも
   コミット 3 から外して整形コミットに寄せた)
3. `wg_x25519.c` の警告対策(§1.4)を PR-A に入れてよいか。入れないと sim:wireguard が CI の
   `-Werror` で落ちる(PR-A の CI と、両方マージ後の nuttx の CI の両方)
4. ~~BUILD_PROTECTED の間欠 fault(§2.3)を PR 前に追うか、既知の問題として PR に書いて出すか~~ → 原因(`wg` のスタックあふれ)が分かり、PR-A で直した(§2.3)

## 6. 公式ルールとの照合 (2026-10-12)

2026-10-12 に両 clone で `git fetch upstream` し、**upstream 先端**で一次資料を読み直した。
nuttx `4bc1ab2fd7`(2026-10-11)、nuttx-apps `74df79a53`(2026-10-11)。行番号はこの版のもの。
10/07 に読んだ版から `CONTRIBUTING.md` は変わっていない(`git diff 20f3b65937 upstream/master -- CONTRIBUTING.md`
が空。`Assisted-by:` の規定は 7/11 の `9748c760be` で入ったもの)。公式サイトの
<https://nuttx.apache.org/docs/latest/contributing/guide.html> は同じ `CONTRIBUTING.md` を取り込んだもので
(`Documentation/contributing/guide.rst` が `.. include:: ../../CONTRIBUTING.md`)、文面も同じだった。

### 6.0 読むべきもの一覧(両リポジトリ)

**nuttx-apps には `CONTRIBUTING.md` が無い。** apps の PR テンプレートの 1 行目が nuttx の
`CONTRIBUTING.md` を指していて、apps も同じ規則に従う。どちらのリポジトリにも `AGENTS.md` や AI/LLM 方針の
専用ファイルは**無い**(`git ls-tree -r` で `agents|claude|copilot|llm|cursor` を検索して 0 件)。AI の規定は
`CONTRIBUTING.md` 1.5 / 1.6 だけで、そこから ASF の方針と Linux カーネルの文書を参照している。

| パス(nuttx `4bc1ab2fd7` / apps `74df79a53`) | 何を求めているか |
|---|---|
| nuttx `CONTRIBUTING.md` | 規則の本体(1.1〜1.17)とテンプレート(2.1 ソース / 2.2 コミット / 2.3 PR)。§6.1 |
| nuttx `INVIOLABLES.md`(`Documentation/introduction/inviolables.rst`) | CONTRIBUTING の冒頭(L5-7)が最初に読めと指示。POSIX 準拠、モジュール構造、コーディング規約の厳守(L43-51)、ライセンス(L56-61:BSD-3 互換・MIT など。コピーレフト不可)、全ユーザー・全ツールチェーン(L63-79) |
| nuttx `Documentation/contributing/workflow.rst` | 書式は nxstyle / checkpatch で確認(L15-22)。整形は機能と別コミット(L26-28)。重い変更は先にメーリングリストで(L30-31)。オリジナルは Apache-2.0 の見出しで(L34-36)。**会社員なら著作権は会社にあることが多く、会社の許可と契約が要る(L38-40)**。**活発に開発中の外部プロジェクトのコードは取り込まない(L44-48)。休眠プロジェクトなら検討される(L50-53)。BSD などライセンスが許しても Apache-2.0 以外は望ましくない(L55-57)** |
| nuttx `Documentation/contributing/making-changes.rst` | fork/branch/rebase の手順。PR 前に「通常は 1 コミットに squash」(L189-191)。件名は `subsystem/area: ...`(L241-278)。新規ファイルは `.github/CODEOWNERS` に自分を足してよい(L288-298)。`.gitmessage` をコミットの雛形に使える(L229-238) |
| nuttx `Documentation/contributing/coding_style.rst` | NuttX C 規約(CONTRIBUTING 2.1 が必須と明記)。ファイル見出しは相対パス + Apache-2.0 文面(L45-53)。**第三者のファイルは見出しにそのライセンスを書き、トップの `LICENSE` / `NOTICE` に NOTE を足す(L56-66)** |
| nuttx `Documentation/contributing/documentation.rst` | 文書のビルド手順(`pipenv` + `make html`、plantuml)と RST の書式(字下げ 2、見出しの記号) |
| nuttx `Documentation/contributing/releases.rst` | リリース手順(本件の提出には関係しない) |
| nuttx `.gitmessage` | コミットの雛形:`maintopic/subtopic: Short, explanatory context about this commit.`、`git commit -s` を忘れない |
| nuttx `.github/PULL_REQUEST_TEMPLATE.md`(apps も同文) | Summary / Impact / Testing の 3 節。「**テスト情報の無い PR は受け付けない。ログを求める**」(L32-33) |
| nuttx `.github/workflows/check.yml`(apps も同等) | PR ごとに `checkpatch.sh -c -u -m -g <base>..HEAD`(L52-53)。`Documentation/**` だけの PR では走らない(L17-18)。`breaking change` ラベルで `-b`。apps は **nuttx master の** checkpatch/nxstyle で検査 |
| nuttx `tools/checkpatch.sh` | `-m`:件名に `:`、**件名 80 文字以内**(L292)、2 行目は空行、`Signed-off-by` 必須(L362-365)、最低 5 行、`Change-Id`/`WIP:` 禁止。`-c` codespell、`-u` UTF-8。`Assisted-by` の書式は**機械検査していない** |
| nuttx `.github/workflows/build.yml` + `arch.yml` + `.github/scripts/depends_on.py`(apps も同等) | Linux の build matrix(`cibuild.sh -c -A -N -R -S testlist/<group>.dat`、L395)。ラベルが「Arch/Board + Size だけ」のときだけ絞り込み、それ以外は**全グループ**(arch.yml L147/L170)。本件の PR は Area ラベルが付くので全グループになる。macOS / msys2 / msvc / OOT のジョブもある(L417-616)。**PR 本文の `depends-on:` 行**を読み、その PR を cherry-pick してからビルドする(L122、depends_on.py L45-52) |
| nuttx `tools/ci/cibuild.sh` / `tools/testbuild.sh` / `tools/ci/testlist/*.dat` | `-e "-Wno-cpp -Werror"`(cibuild L150)。testbuild は**ビルド後に `tools/refresh.sh --silent` で defconfig が正規形か、木が汚れていないかを検査**(L429-450)。sim:wireguard は `sim-03.dat`(`/sim/*/*/*/[o-z]*`)に入る |
| nuttx `.github/workflows/doc.yml` | `Documentation/**` を触る PR で python 3.10、`pipenv sync`、`pipenv run make html`(L43-51)。`Documentation/Makefile` の `SPHINXOPTS` に `-W`(L27) |
| nuttx `.github/workflows/lint.yml` | super-linter(Python black/flake8/isort、YAML)。本件は .py/.yml を足さないので対象外 |
| nuttx `.github/labeler.yml` / `pr_labeler.yml` | パスで Area/Arch/Board ラベル、差分量で Size ラベル(CI の選択に使う) |
| nuttx `.pre-commit-config.yaml` / `.editorconfig` | 任意。末尾空白・改行、cmake-format、`checkpatch.sh -c -f` |
| ASF <https://www.apache.org/legal/generative-tooling.html> | §6.1 (a) |

### 6.1 規則ごとの照合

**(a) 生成 AI(CONTRIBUTING.md 1.5 L97-149、1.6 L152-163)**

- 生成ツール/AI を開発・コミットメッセージ作成などに使った**全コミット**に `Assisted-by:` が必須(L114-117)。
  使っていなければ省略可。ASF の `Generated-by:` 推奨を `Assisted-by` に読み替えたもの(L117-121)
- 位置は**署名(`Signed-off-by`)の上**(L111-112:「5. Signature」「6. `Assisted-by: ` above the signature」)
- 書式 `Assisted-by: AGENT_NAME:MODEL_VERSION [TOOL1] [TOOL2]`(L126-134)。AGENT_NAME はツール名、
  MODEL_VERSION は具体的なモデル版、TOOL は任意の専門解析ツール。例 `Assisted-by: Claude:claude-3-opus coccinelle sparse`(L135)
- **AI は `Signed-off-by` を付けてはならない。人だけが法的に証明できる**(L123-124)
- 1.6:必須項目は topic / description / signature / `Assisted-by:`(該当時)。無いものは自動で差し戻し
- PR 本文での開示は**規則上は求められていない**(テンプレートにも欄が無い)
- ASF(2026-08 更新):ツールの利用規約が OSD と矛盾しないこと、出力に第三者の素材が無いか許諾があること、などの条件。
  開示はコミットメッセージの `Generated-by: <Name of Tool> <Version>`(NuttX はこれを `Assisted-by:` に置き換えた)。
  人が選択・編集した部分は著作物になりうる
- Linux カーネル <https://docs.kernel.org/process/coding-assistants.html>(1.5 が参照):git・gcc・make・
  エディタなどの基本ツールは書かない。人間の提出者が全コードの確認、ライセンス適合、DCO の署名、全責任を負う
- upstream の実例(2026-06 以降):`Claude Code:claude-opus-5-5` が 131 件、`Claude:claude-opus-5-5` 19 件、
  `Codex:GPT-6` 30 件など。いずれも `Assisted-by:` の次の行が `Signed-off-by:`

**本シリーズで使う文面**(2026-10-12 本人が確定:ツールは Claude Code、モデルは Claude Opus 5.5。
書式の例と upstream の実例に合わせ、モデルはハイフンの ID `claude-opus-5-5` で書く):

```
Assisted-by: Claude Code:claude-opus-5-5
Signed-off-by: satoru akita <wwlap24@gmail.com>
```

- **これまでの記録には Codex を使った作業も出てくる**(merge-strategy §3 H1)。Codex も使ったなら、
  そのモデル名を確かめて `Assisted-by: Codex:<MODEL_VERSION>` を**もう 1 行**、Claude Code の行の下・署名の上に足す
  (CONTRIBUTING は複数ツールの書き方を定めていない。1 ツール 1 行は選択)。最終的な一覧は本人が確定する
- 2026-10-12 の件名の書き換え(§6.2)は Claude Code(`claude-opus-5-5`)で行った。コミットメッセージの作成も
  1.5 の対象(「writing commit messages」)なので、少なくとも全コミットに上の 1 行が当てはまる
- PR 本文の任意の開示文(pr-drafts.md の各 Summary 末尾に置き場所がある):

  > Generative AI tooling (Claude Code, claude-opus-5-5) assisted with this change; every commit
  > carries an Assisted-by: trailer. I have reviewed and tested all of it and take responsibility for it.

**(b) コミットメッセージ(CONTRIBUTING.md 1.5 L103-112、2.2 L412-446、`.gitmessage`、checkpatch.sh)**

| 規則 | 出典 | 本シリーズ(`pr-latest/*`、10/12) |
|---|---|---|
| 件名は「領域の接頭辞、`:`、短い自己説明の文脈、`.`」 | 1.5 L105-106、`.gitmessage` L2 | **10/10 版は末尾の `.` が無く、`:` の後が小文字だった → 直した**(例 `crypto/chachapoly: Place the 64-bit nonce in the last eight bytes.`)。upstream の実際は両方混在だが、規則と雛形に合わせた |
| 件名 80 文字以内、次の行は空行 | checkpatch.sh L292, L345-348 | 最長 73 文字(`drivers/net/netdev_upperhalf: Accept IP-only lower halves for WireGuard.`) |
| 本文:何を・どう・なぜ(1.3 の項目) | 1.5 L108-109、1.3 L64-74 | 全コミットにある。試験ログは「PR にあれば省略可」(L100-101) |
| 署名は `git commit -s` で作るもの。必須 | 1.5 L111、1.6 L159 | **未署名(全 12 コミット)**。本人の作業 |
| `Assisted-by:` は署名の上 | 1.5 L112 | **未記入**。本人の作業 |
| 業務用メールアドレス(該当する場合) | 1.16 L365-366 | 作者は `wwlap24@gmail.com`。§6.5 の 4 |
| 実験的な機能は件名と PR 題に `[EXPERIMENTAL]` | 1.11 L253-258 | 付けていない(merge-strategy §6 の 4) |
| breaking change は `!` と `BREAKING CHANGE:` | 1.13 L320-326 | 該当しない(全部 `CONFIG_NET_WIREGUARD` 既定 n の下) |

**(c) PR(CONTRIBUTING.md 1.3 L62-87、1.7 L166-195、1.8 L198-219、1.9 L226-238、2.3 L449-502)**

| 規則 | 出典 | 本シリーズ |
|---|---|---|
| テンプレート(Summary / Impact / Testing / Self-Check)の**全項目**が必須 | 1.7.1 L168-170、2.3 L454-502 | **10/10 の下書きは Self-Check 節が無く、Impact が項目別でなかった → pr-drafts.md を直した** |
| **実機 1 台以上**のビルド・実行ログが必須。QEMU は数えない(1.14 で明記) | 1.3 L76-78、1.7.2 L171-172、1.9 L230-231、1.14 L339-340 | ESP32-S3 は 10/12 の SHA で取得済み(FLAT、[evidence/esp32s3-pr-latest-2026-10-12.md](evidence/esp32s3-pr-latest-2026-10-12.md))。Spresense は未取得 |
| 1 PR 1 機能。別機能は別 PR | 1.7.3-4 L173-176 | 5 PR に分割済み |
| 各コミットが単独でビルド・実行・互換を壊さない | 1.7.5 L177-179 | §6.6 |
| 束ねるしかない場合は「他に方法が無く、breaking change ではない」と明記 | 1.7.9 L184-187 | PR-K1 本文に記載 |
| 新機能は**同じ PR に**文書。apps のコードの文書は nuttx に別 PR | 1.7.7 L182、1.8 L202-212 | PR-K1 に wireguard.rst、apps の文書は PR-D |
| 文書のビルドログは歓迎 | 1.8 L217 | §6.6 |
| WIP は `[WIP]` とドラフト | 1.7.8 L183 | 該当しない |
| 依存は本文で示す | 1.3 L73-74 | **CI が読むのは行頭の `depends-on: <owner>/<repo>/pull/<N>`(または URL)だけ。`#1234` や `Depends on #1234` は読まない**(depends_on.py L14-21, L45-52)。10/10 の下書き(`Depends on #NNNN`)を直した |
| push のたびに CI 一式が走る。完成したものだけを出す | 1.7 L192-195 | merge-strategy §5 のとおり |

### 6.2 `pr-latest/*` に行った変更(2026-10-12、ローカルのみ)

署名・`Assisted-by:` は**付けていない**。push もしていない。10/10 版は `bak/pr-latest-20261010/*`
(nuttx 4 本、apps 1 本)として残した。

1. **upstream 先端に載せ替え**(nuttx `0916f1a561` → `4bc1ab2fd7`、17 コミット先。apps `da92a492b` → `74df79a53`)。
   競合なし。間の upstream で本シリーズのファイルに重なるのは `tools/nxstyle.c`(+14 行、別の配列)だけ
2. **件名を 1.5 の形に**:`:` の後を大文字、末尾に `.`。本文・作者・作者日時は変えていない
   (`git range-diff` で差は件名だけ)
3. **sim:wireguard の defconfig を正規形に**(`boards/sim: Add the sim:wireguard configuration.` の木だけ変更):
   `CONFIG_NETUTILS_PING=y` と `CONFIG_NSH_LINELEN=256` を削除。CI の `testbuild.sh` は `refresh.sh` で defconfig を
   正規化し、差が出ると「木が汚れた」として FAIL にする。この 2 行は他の選択から決まる値で、`savedefconfig` が落とす
   (§6.6 の 1 回目で FAIL を確認)
4. **PR-A に PROTECTED のスタック既定値を追加**(2026-10-12、§2.3):`system/wg/Kconfig` の `SYSTEM_WG_STACKSIZE` を
   `BUILD_PROTECTED` のとき 6144 に(help を含めて 9 行)。`system/wg` のコミットに含めた。前の先端
   (`373681354` + `fc640afc4`)は `bak/pr-latest-20261012/system-wg` として残した。§6.6 の PR-A `fc640afc4` の結果は
   この変更の前のもの

| PR | ブランチ | コミット(古い順) |
|---|---|---|
| PR-C | `pr-latest/crypto-chachapoly` | `a62e8dbf54` crypto/chachapoly: Place the 64-bit nonce in the last eight bytes.<br>`5d66c8901e` crypto/testmngr: Add ChaCha20-Poly1305 and XChaCha20-Poly1305 KATs. |
| PR-N | `pr-latest/nxstyle-wg` | `66218ee3e7` tools/nxstyle: Skip the vendored X25519 in system/wg. |
| PR-K1 | `pr-latest/wireguard-driver` | `73474ea80c` net: Fix nxstyle issues in netdev_upperhalf.c and netdev_register.c.<br>`52be44b168` drivers/net/netdev_upperhalf: Accept IP-only lower halves for WireGuard.<br>`31231d4965` net/netdev: Add the WireGuard control ioctls.<br>`486489718c` drivers/net/wireguard: Add the WireGuard device.<br>`2901802758` boards/sim: Add the sim:wireguard configuration.<br>`0b4ed6ec77` Documentation: Add the WireGuard network device. |
| PR-D | `pr-latest/doc-system-wg` | `237b6e538e` Documentation: Add the system/wg command. |
| PR-A | apps `pr-latest/system-wg` | `90a390e0e` system/wg: Add a WireGuard configuration command.<br>`3a54cc458` LICENSE: Add the STROBE X25519 used by system/wg. |

`pr/*`(10/07 base)は触っていない。`pr/*` の sim:wireguard defconfig も同じ 2 行を持つので、`pr/*` から出すなら同じ修正が要る。

### 6.3 見つかった差(ギャップ)

| # | 差 | 根拠 | 状態 |
|---|---|---|---|
| R1 | `Assisted-by:` が無い | 1.5 L114-117 | 本人(文面は §6.1 (a)) |
| R2 | `Signed-off-by:` が無い | 1.5 L111、1.6 L159、checkpatch L362-365 | 本人(§6.4 のコマンド) |
| R3 | 件名の形(末尾 `.`、大文字) | 1.5 L105-106、`.gitmessage` | **直した**(§6.2) |
| R4 | sim:wireguard の defconfig が正規形でない → CI の Linux ビルドが FAIL | testbuild.sh L429-450 | **直した**(§6.2) |
| R5 | **PR-K1 を apps master で CI にかけると sim:wireguard が FAIL**:defconfig の `CONFIG_SYSTEM_WG=y` / `CONFIG_SYSTEM_WG_CONFIG_PATH` は apps の PR-A が入るまで存在しない Kconfig 記号で、`refresh.sh` が消す。PR-K1 のマージ後・PR-A のマージ前は、sim-03 を回す他人の PR の CI も同じ理由で落ちる | build.yml(apps master を checkout)、testbuild.sh L432 | **判断待ち**(§6.5 の 2) |
| R6 | 依存の書き方。CI は `depends-on:` 行だけを読む | depends_on.py L14-21, L52 | pr-drafts.md を直した |
| R7 | PR テンプレートの Self-Check 節・Impact の各項目が下書きに無い | 2.3 L454-502 | pr-drafts.md を直した |
| R8 | 実機ログ:ESP32-S3 は取得済み([evidence/esp32s3-pr-latest-2026-10-12.md](evidence/esp32s3-pr-latest-2026-10-12.md))。Spresense は未取得。署名後に SHA が変わるので、PR に貼るのは署名後の SHA で取り直したもの | 1.7.2、1.9 | 本人(§3 (b)) |
| R9 | `wg_noise.c` は**開発が続いている** wireguard-lwip(BSD-3)由来。workflow.rst は活発なプロジェクトのコードは取り込まない、Apache-2.0 以外は望ましくない、としている | workflow.rst L44-57 | **判断待ち**(§6.5 の 3)。wireguard-lwip の最新コミットは 2026-08-14(GitHub API で確認) |
| R10 | 会社員の場合の著作権・契約、業務用メール | workflow.rst L38-40、1.16 L365-366 | **決定**:個人の `wwlap24@gmail.com`、勤務先とは無関係(§6.5 の 4) |
| R11 | making-changes.rst は「PR 前は通常 1 コミットに squash」と書く。本シリーズは PR 内を分けている | making-changes.rst L189-191。CONTRIBUTING 1.7.5 L177-179 は複数コミットを認める | 規則(CONTRIBUTING)上は可。レビューで squash を求められたら従う |
| R12 | `wg_x25519.c` に STROBE 由来の誤記 `x1 = (const uint8_t *)x1;`(本来 `x1i`)。`X25519_MEMCPY_PARAMS 1` の構成では、整列済みの写しを作ったのに整列していない入力を読み続ける。wireguard-lwip が 2026-08-14 に同じ箇所を直した(PR #17、ARMv6-M で unaligned access の例外) | apps `system/wg/wg_x25519.c` L281 | **対応済み**:PR-A の system/wg コミットで修正(§6.5 の 5)。CI の規則違反ではない |
| R13 | macOS / msys2 / msvc の CI ジョブ、他アーキテクチャのグループは再現していない | build.yml L471-616 | 未実施(§6.6) |
| R14 | BUILD_PROTECTED で `wg` のスタックがあふれ、QEMU の実行が間欠的に fault する | [evidence/protected-fault-2026-10-12.md](evidence/protected-fault-2026-10-12.md) | **直した**(PR-A、§2.3・§6.2)。QEMU で 20/20 PASS。実機では未確認 |

### 6.4 署名の手順(直したもの)

10/10 版(§3 (a))からの変更点:base を 10/12 の載せ替え先に、`Assisted-by:` を §6.1 (a) の文面に、
Codex 用の 2 行目を任意で。`git commit --amend --no-edit --trailer A --trailer S` は**与えた順に**末尾へ足すので、
`Assisted-by:` が署名の上に来る(同じ引数の `git interpret-trailers` をメッセージ本文に当てて確認。§6.6)。
`git commit -s` は署名を先に置くので使わない。

```bash
# 本人が確定してから実行する(Codex も使ったなら AB2 の 2 行を有効にする)
AB='Assisted-by: Claude Code:claude-opus-5-5'
# AB2='Assisted-by: Codex:<MODEL_VERSION>'
SOB='Signed-off-by: satoru akita <wwlap24@gmail.com>'   # 名義を変えるならここ(§6.5 の 4)
SIGN="git commit --amend --no-edit --trailer \"$AB\" --trailer \"$SOB\""
# SIGN="git commit --amend --no-edit --trailer \"$AB\" --trailer \"$AB2\" --trailer \"$SOB\""

cd /c/Users/0000400096/workspaces/nuttx
git status --short                     # 空であること
git fetch upstream                     # 先端が動いていたら先に載せ替える(merge-strategy §5)
git switch pr-latest/doc-system-wg
git rebase --update-refs --exec "$SIGN" 4bc1ab2fd7   # PR-C / K1 / D の 3 本が書き換わる
git switch pr-latest/nxstyle-wg
git rebase --exec "$SIGN" 4bc1ab2fd7
git switch master

cd /c/Users/0000400096/workspaces/nuttx-apps
git switch pr-latest/system-wg
git rebase --exec "$SIGN" 74df79a53
git switch master
```

確認:

```bash
cd /c/Users/0000400096/workspaces/nuttx
git range-diff 4bc1ab2fd7..237b6e538e 4bc1ab2fd7..pr-latest/doc-system-wg   # 差はメッセージ末尾の trailer だけ
git log --format='%h %(trailers:key=Assisted-by,key=Signed-off-by,separator=%x20|%x20)' 4bc1ab2fd7..pr-latest/doc-system-wg
./tools/checkpatch.sh -c -u -m -g 4bc1ab2fd7..pr-latest/doc-system-wg       # CI と同じ。Missing Signed-off-by が消えること
```

### 6.5 本人が決めること(merge-strategy §6 と本書 §5 に追加)

1. ~~`Assisted-by:` の最終的な一覧~~ → **決定(10/12)**:`Assisted-by: Claude Code:claude-opus-5-5`。Codex も使っていた場合だけ、本人が 2 行目に `Assisted-by: Codex:<モデル>` を足す
2. **R5 の順序問題**。考えられる形(どれも未実施):
   - (i) PR-K1 の sim:wireguard から `CONFIG_SYSTEM_WG*` を外し(driver だけをコンパイルする構成)、PR-A のマージ後に
     PR-D で足す。PR-D は Documentation だけでなくなるので build/check ジョブも走る
   - (ii) PR-K1 の本文に `depends-on: apache/nuttx-apps/pull/<PR-A>` を書き、PR の CI には PR-A を当てさせる。
     ただし PR-A は PR-K1 の ABI に依存するので相互依存になり、片方が先にマージされた時点で master 側の CI が落ちる
     (1.12 の「nuttx と nuttx-apps を同時に変える」に当たりうる)
   - (iii) (i) と同じで、wg 付きの構成は PR-A 後の独立した小さな PR にする
3. **R9**:wireguard-lwip 由来の `wg_noise.c` を BSD-3 のまま入れることの説明(workflow.rst L44-57)。
   dev@ の論点に入れるか、PR-K1 本文にどう書くか
4. ~~R10~~ → **決定(10/12)**:作者・署名は個人の `wwlap24@gmail.com`。個人としての貢献で、勤務先とは関係しない(本人の判断)
5. ~~R12~~ → **対応済み(10/12)**:PR-A で直した。`x1` が整列済みの写し `x1i` を指すようにし、ファイル冒頭の改変の説明に「この 1 行だけは upstream から変えた、wireguard-lwip PR #17 と同じ修正」と書いた
6. 出す系統を `pr-latest/*`(10/12)にするか。`pr/*` は R3・R4 が未修正

### 6.6 CI の再現(2026-10-12、Docker)

環境:`nuttx-wg-ci:latest`(Ubuntu 24.04、gcc 13.3、riscv64-unknown-elf-gcc、codespell/cvt2utf/black/isort/
flake8/cmake-format)に curl/unzip を足したもの。ローカル clone を `/src` に読み取り専用で mount し、中で
`git clone --shared`。公式 CI イメージ(`ghcr.io/apache/nuttx/apache-nuttx-ci-linux`)ではない。スクリプトは
scratchpad の `ci1012/`(setup.sh / check.sh / build.sh / percommit.sh / run3.sh)。**どれもコミットを変更しない。**

**check.yml の再現**(PR ごとに CI と同じ `checkpatch.sh -c -u -m -g <base>..HEAD`):

| PR | 範囲 | 結果 |
|---|---|---|
| PR-C | `4bc1ab2fd7..pr-latest/crypto-chachapoly`(2) | `Missing Signed-off-by` ×2 だけ。codespell・UTF-8・nxstyle の指摘なし |
| PR-N | `..pr-latest/nxstyle-wg`(1) | 同上 ×1 |
| PR-K1 | PR-C に積んだまま(8)/PR-C マージ後(6) | 同上 ×8 / ×6 |
| PR-D | `pr-latest/wireguard-driver..`(1) | 同上 ×1(実際の CI では Documentation だけの PR なので check は走らない) |
| PR-A | nuttx master の checkpatch | **`wg_x25519.c` で nxstyle エラー多数**(PR-N が前提であることの確認) |
| PR-A | PR-N を入れた nuttx の checkpatch | `Missing Signed-off-by` ×2 だけ |

**署名後のメッセージ**:全 12 コミットの本文に、§6.4 と同じ引数の `git interpret-trailers`
(`Assisted-by: AGENT_NAME:MODEL_VERSION`、`Signed-off-by: AuthorName <Valid@EmailAddress>` の仮の値)を当て、
`checkpatch.sh -m -g --stdin` に通した:**12 件とも `All checks pass`**、末尾は `Assisted-by:` → `Signed-off-by:` の順。
コミットは作っていない。

**build.yml の再現**(`cd tools/ci && ./cibuild.sh -A -N -R -S <list>`。cibuild が `-e "-Wno-cpp -Werror"` を付け、
testbuild が defconfig の正規形と木の汚れを検査):

| 回 | nuttx / apps | 構成 | 結果 |
|---|---|---|---|
| 1 | PR-C 先端 `5d66c8901e` / apps master | sim:crypto, sim:nsh | **PASS**(rc=0、208 秒) |
| 1 | PR-K1 先端(defconfig 修正前 `bcbcab3376`)/ apps master | sim:wireguard | **FAIL**:refresh で `CONFIG_NETUTILS_PING=y`、`CONFIG_NSH_LINELEN=256`、`CONFIG_SYSTEM_WG=y`、`CONFIG_SYSTEM_WG_CONFIG_PATH` が消え、木が汚れる(4 回再試行して同じ)。R4 と R5 |
| 1 | PR-D 先端(修正前 `e84831c5f1`)/ PR-A `fc640afc4` | sim:wireguard ほか | **FAIL**:apps に system/wg があっても `NETUTILS_PING` と `NSH_LINELEN` の 2 行が消える(R4)。木が汚れたまま次の構成に進むので、同じ実行の後続構成の結果は使えない |
| 3 | PR-D 先端 `237b6e538e`(修正後)/ PR-A `fc640afc4` | sim:wireguard, sim:crypto, sim:nsh, sim:nettest, sim:usrsocktest, sim:tcpblaster, sim:vpnkit, CMake の sim:nsh / nettest / usrsocktest, rv-virt:netnsh64, rv-virt:knetnsh64 | **sim の 7 構成と CMake の 3 構成はすべて 1 回目で PASS**(defconfig の正規形・木の汚れの検査を含む)。rv-virt:netnsh64 は `math.h: No such file or directory` で FAIL(このイメージの riscv64-unknown-elf に libc/libm のヘッダが無い。本シリーズの変更とは関係しない環境の差。公式 CI イメージでは未確認)。そのため rv-virt:knetnsh64 の結果は無い |
| 3 | PR-K1 先端 `0b4ed6ec77` / apps master | sim:wireguard | **FAIL(確認済み)**:refresh で消えるのは `CONFIG_SYSTEM_WG=y` と `CONFIG_SYSTEM_WG_CONFIG_PATH` の 2 行だけ(R5)。R4 の 2 行は消えない |
| 3 | コミットごとの `-Werror` ビルド(コードを含む 10 コミット:PR-C 2、PR-K1 6、PR-A 2。PR-N と PR-D は対象外) | §2.2 と同じ | **全 10 件 PASS、警告 0**。PR-C の 2 件目は起動時の KAT も PASS。PR-K1 のデバイス追加以降の 3 件は、apps の system/wg なしで `wg0` が登録されることも確認 |
| 3 | sim 一式・CMake・BUILD_KERNEL(`tip.sh`、nuttx `237b6e538e` / apps `fc640afc4`) | §2.3 と同じ | **すべて PASS**:sim:wireguard ビルド(警告 0)、sim 試験一式 8 本(369 秒)、CMake/Ninja(T8)、rv-virt:knetnsh64 の BUILD_KERNEL ビルドと実行(Linux の WireGuard と双方向、負荷中の再設定と down/up から復帰) |

| 4 | PR-A を直した後(apps `90a390e0e` + `3a54cc458`:PROTECTED のスタック既定値と `wg_x25519.c` の整列の修正)の コミットごとの `-Werror` ビルドと、sim 一式・CMake(nuttx `237b6e538e`) | §2.2・§2.3 と同じ | **すべて PASS**:apps の 2 コミットとも警告 0。sim 一式(369 秒、NuttX が作った鍵で Linux の WireGuard とつながる試験を含む)、CMake/Ninja |

**doc.yml の再現**(`python:3.10`、`pipenv sync`、`pipenv run make html`。`SPHINXOPTS` に `-W`):
PR-D 先端(修正前 `e84831c5f1`)**PASS**(303 秒、`applications/system/wg/index.html` と
`os/drivers/special/net/wireguard.html` を生成)、PR-K1 先端(修正前 `bcbcab3376`)**PASS**(332 秒)。
defconfig の修正は `Documentation/` を変えないので、修正後の SHA でも文書の木は同じ。

**再現していないもの**:公式 CI イメージでのビルド、他アーキテクチャのグループ(arm / xtensa / arm64 など。
ESP32-S3 の xtensa ツールチェーンはこのイメージに無い)、macOS / msys2 / msvc / OOT のジョブ、codechecker、
lint.yml(対象ファイルなし)、実機。

## 7. 2026-12-27 の upstream への追従(`pr-2612/*`)

10/11 の upstream に載っていた `pr-latest/*` を、2026-12-26 の upstream 先端(nuttx `cc6d5de3c5` /
apps `ef381fa27`)に載せ替えた。追従は**ビルドが通るのに要る分だけ**にとどめ、新しく入った機能
(`d_alloc`、IPv4 の複数アドレス、VLAN の netpoll など)には合わせていない。戦略は issue #23。

- `pr-latest/*`(fork 上も、ローカルも)は**そのまま残してある**。新しいブランチは `pr-2612/*`
- 作業ツリー: nuttx `../nuttx-wt-2612`、apps `../nuttx-apps-wt-2612`(`git worktree`)
- **まだ署名していない**(`Signed-off-by:` も `Assisted-by:` も無い。§3 (a) は同じ手順で使える)

### 7.1 ブランチと SHA

| PR | リポジトリ | ブランチ | コミット |
|---|---|---|---|
| PR-C | nuttx | `pr-2612/crypto-chachapoly` | `17fde2c5f3` crypto/chachapoly / `ce01673bdc` crypto/testmngr |
| PR-N | nuttx | `pr-2612/nxstyle-wg` | `ad33cca335` |
| PR-K1 | nuttx | `pr-2612/wireguard-driver`(PR-C の上) | `bf60aa3bbf` netdev_upperhalf / `a3fcf75c82` ioctls / `40e69d5f3f` driver / `b3a7739b22` sim:wireguard / `ed32ae59fb` Documentation |
| PR-D | nuttx | `pr-2612/doc-system-wg`(PR-K1 の上) | `a01cb092cf` |
| PR-A | apps | `pr-2612/system-wg` | `ad2e9fb85` system/wg / `359a94fb1` LICENSE |

**PR-K1 は 6 コミットから 5 コミットになった。** 最初の「nxstyle の整形だけ」のコミットは、upstream が
同じ整形を済ませていたので空になり、消えた。

### 7.2 upstream の変更に合わせて直したもの

| upstream の変更 | 影響 | 直したこと(どのコミットか) |
|---|---|---|
| `e858ea7916` !net: encode direction and size in SIOC | CAN が `0x0046`〜`0x0048` を使い始め、WireGuard の `0x0046`〜`0x004A` と**衝突** | 番号を `0x0049`〜`0x004D` に移した(ioctls)。**サイズは入れない**: `net_ioctl_arglen()` が最後に `_IOC_SIZE(cmd)` を返すようになったので、サイズを入れると usrsock のデーモン(GS2200M)が wg0 宛ての ioctl を横取りする。`_SIOC(nr)`(サイズ 0)のままにし、理由をヘッダと `netdev_wireguard_ioctl()` のコメントとコミットメッセージに書いた。**dev@ で聞く論点** |
| `e2900759ce` txdone を VLAN の子に無条件で伝える / `netdev_upper_vlan_foreach()` が `net_lock` でなくデバイスロックを取る | コミット 2 の早期 return とぶつかる | upstream の新しい形の上に、同じ早期 return を入れ直した。d_lock は再帰ミューテックスなので同じスレッドからの再入でデッドロックはしないが、非 Ethernet の親に VLAN の子が無いことは変わらない。コメントとメッセージを新しいロックに合わせた(netdev_upperhalf)。`NET_LL_TUN` を `ip_input()` に渡す変更は、`netdev_upper_input()` に移った switch に入れ直した |
| `9a4364d3ce` iob: eliminate iob_qentry_s resource pool | `IOB_NCHAINS` が無くなり、IOB キューにチェーンヘッドが要らなくなった | `mm/iob/Kconfig` の `default IOB_NBUFFERS if NET_WIREGUARD` と、`wireguard.c` の `#error`(`IOB_NCHAINS < 1`)を**削除**(driver)。9 月の Kconfig の穴(Spresense で `IOB_NCHAINS=0`)は、upstream の変更でそもそも起きなくなった |
| `e4f87dfba5` iob_tryadd_queue() の削除 / `iob_add_queue()` が void に | RX キューへの追加が失敗しなくなった | `netpkt_tryadd_queue()` とその失敗分岐を `netpkt_add_queue()` に置き換え(driver)。キューの長さの上限は、もともと IOB プールの大きさで決まっている |
| `dbd7c938b7` !fs/poll: Use struct pollfd_s for the kernel side | `psock_poll()` の型が変わった | `struct pollfd` → `struct pollfd_s`、`<nuttx/poll.h>` を追加(driver)。`arg` / `cb` は同じ |
| TX quota の廃止(`lower->quota[]`) | 「一杯なら `-EBUSY` を返し、上位層が積み直す」方式に | `quota[]` の設定 2 行と、使われなくなった `WG_RX_QUOTA` を削除(driver)。`wg_transmit()` は常にパケットをその場で処理し(キューに積むか捨てる)、`txdone` を呼んで `OK` を返すので、`-EBUSY` を返すことはなく、動きは変わらない |
| checkpatch の新しい規則: ヘッダで `EXTERN` を定義しない | `include/nuttx/net/wireguard.h` | `extern "C"` だけの形に(ioctls) |
| checkpatch の新しい規則: Make.defs を変えたら同じディレクトリの CMakeLists.txt も | `drivers/net/Make.defs` は新しいディレクトリの Make.defs を include するだけ | CMake 側は、同じコミットで足した `drivers/net/wireguard/CMakeLists.txt` を `nuttx_add_subdirectory()` が拾うので揃っている。そのことを書いた上で `[skip-cmake-parity]` を付けた(driver のメッセージ) |
| apps: Kconfig にも SPDX の見出しが必須に | `system/wg/Kconfig` | `system/ping/Kconfig` と同じ Apache-2.0 の見出しを付けた(system/wg) |
| `4bd1de85db` !sched: remove CONFIG_SMP_NCPUS | ドライバは使っていない。試験スクリプトの CPU 数の読み取りが壊れた(SMP のイメージを 1 hart で起動して止まる) | `scripts/kernel/verify-knetnsh-wg.sh` を `CONFIG_NCPUS` に対応させ、行が無いときは 4 とした |

競合を解いたファイル: `drivers/net/netdev_upperhalf.c`、`net/netdev/netdev_ioctl.c`(bridge の分岐と並べた)、
`LICENSE`、`drivers/net/Make.defs`、`net/Kconfig`、`mm/iob/Kconfig`、`tools/nxstyle.c`。apps は競合なし。

### 7.3 検査結果(すべて Docker。sim は x86_64 の gcc 13、RISC-V は xPack `riscv-none-elf-gcc` 14.3.0 = upstream CI と同じ)

| 項目 | 結果 |
|---|---|
| `verify-pr-series.sh`(各コミットを 1 つずつ checkout して `checkpatch.sh -c -u -g` とメッセージ検査。codespell・cvt2utf・cmake-format あり) | **全 11 コミット PASS**(署名は未要求) |
| コミットごとのビルド(sim:wireguard の defconfig、`EXTRAFLAGS="-Wno-cpp -Werror"`。nuttx 側は apps を upstream のまま、apps 側は nuttx の PR-D 先端) | **全 11 コミット PASS**。`NET_WIREGUARD=y` になるのはドライバのコミットから |
| sim 一式 `verify-sim-wg-suite.sh`(nuttx `a01cb092cf` + apps `359a94fb1`。相手は Linux カーネルの WireGuard) | **全 PASS**: runtime / ioctl / KAT / negotiation / multipeer / replay / zeroize / keyfile faults |
| BUILD_KERNEL `rv-virt:knetnsh64`(1 CPU)+ `verify-knetnsh-wg.sh` | **PASS**(両方向のトンネル、flood と再設定と down/up の後に復旧)。この 1 回だけ Ubuntu の `gcc-riscv64-unknown-elf` でビルドした |
| BUILD_KERNEL `rv-virt:knetnsh64_smp`(`CONFIG_NCPUS=4`、QEMU `-smp 4`) | **PASS**(同上、4 CPU) |
| BUILD_PROTECTED `rv-virt:pnsh64`(`build-pnsh-wg.sh` + `verify-pnsh-wg.sh` を 20 回) | **20 回中 20 回 PASS**(MPU の境界を越えた設定、Linux とのトンネル、down/up。例外・アサートなし)。QEMU の MPU モデルで、実シリコンではない |
| CMake/Ninja(`build-cmake-wg.sh sim:nsh`) | **PASS**。`wireguard.c.o` `wg_crypto.c.o` `wg_noise.c.o` `wg_tai64n.c.o` `wg_main.c.o` を確認 |

**環境の罠(WireGuard とは無関係):** Ubuntu の `gcc-riscv64-unknown-elf` では、**WireGuard なしの
upstream の `rv-virt:pnsh64` も** `libs/libc/signal/sig_longjmp.c` の `setjmp.h` で止まる。upstream CI と
同じ xPack の `riscv-none-elf-gcc` 14.3.0 では通る。RISC-V の試験は xPack で行うこと。

### 7.4 まだやっていないこと
- 実機(G5)。署名後の SHA で ESP32-S3 と Spresense を取り直す
- macOS、公式 CI イメージ、xtensa など他アーキテクチャのビルド
- fork への push(`pr-2612/*`)

## 8. 2026-12-30: TX の修正を入れた候補(`pr-2612b/*`)と、小さい PR 2 本

### 8.1 何を変えたか

- **TX のバックプレッシャー修正**(`perf/wg-tx-backpressure` の `7448ad1b6a` + `611c277c1b`)を、ドライバを足すコミットにまとめた。送信の列が一杯なら、暗号化の前に `-EBUSY` を返す。上位層はパケットを持ったまま待ち、`netdev_lower_txdone()` の後に送り直す。コミットメッセージにも 1 文足した。§7.2 の表の「TX quota の廃止」の行にある「`-EBUSY` を返すことはない」は、ここで変わった
- ドライバの文書(`wireguard.rst`)に、usrsock のボード(Spresense + GS2200M)ではアプリのソケットがデーモンに渡り、wg0 を通るのはカーネル自身が返すもの(ICMP など)だけ、という制約を 1 段落足した
- コードの木は、ESP32-S3 で測った `perf/wg-tx-backpressure` と**同じ**(文書の 8 行だけ違う)
- `pr-2612/*` はそのまま残した。新しいブランチは `pr-2612b/*`。fork に push 済み、**未署名**

| PR | ブランチ | コミット |
|---|---|---|
| PR-C | `pr-2612b/crypto-chachapoly` | `17fde2c5f3` / `ce01673bdc`(`pr-2612` と同じ) |
| PR-K1 | `pr-2612b/wireguard-driver` | `bf60aa3bbf` / `a3fcf75c82` / `e7402c3265` driver / `b056a1d55e` sim / `b40e53d722` Documentation |
| PR-D | `pr-2612b/doc-system-wg` | `32282699ad` |
| PR-A | apps `pr-2612/system-wg` | `ad2e9fb85` / `359a94fb1`(変更なし) |
| PR-K0 | `fix/rtc-hires-tick-fallback` | `74ec7f8670`(#9 の修正。`cc6d5de3c5` の上) |
| PR-L | `esp32s3/usbserial-lowputc` | `b56a07c6f2`(ESP32-S3 の USB コンソール。`cc6d5de3c5` の上) |

### 8.2 検査結果

| 項目 | 結果 |
|---|---|
| `verify-pr-series.sh`(PR-C 2、PR-K1 5、PR-D 1、PR-A 2、PR-K0 1) | **全 PASS**(署名は未要求)。PR-A は PR-N の nxstyle(`/opt/tools-nx`)で検査 |
| コミットごとのビルド(sim:wireguard、`-Wno-cpp -Werror`、apps は upstream `ef381fa27`) | **8/8 PASS**。文書の段落を足す前の SHA で実施(コードは同じ) |
| sim 一式 `verify-sim-wg-suite.sh`(文書の段落を足す前の先端 `32de7ce94d` + apps `359a94fb1`) | **PASS: complete sim suite** |
| PR-K0: checkpatch、stock `spresense:wifi`(iS110B v1.0C)のビルド | PASS。実機では**書き込み後の再起動では差が出ない**(修正なしでも起動する)。冷えた起動(USB の抜き差し)では**修正なしは起動が止まり、修正ありは NSH まで起動**(2026-12-30、[evidence/rtc-coldboot-2026-12-30](evidence/rtc-coldboot-2026-12-30/README.md)) |
| PR-L: checkpatch / nxstyle、ESP32-S3 実機 | PASS。`/proc/mempool` の表が出る。37 分の連続運転で USB 切れ 0 回 |
| RISC-V の KERNEL / PROTECTED(xPack `riscv-none-elf-gcc` 14.3.0、nuttx `32282699ad` + apps `359a94fb1`) | **全 PASS**:rv-virt:knetnsh64 と knetnsh64_smp(4 CPU)のビルドと Linux の WireGuard との双方向の試験、rv-virt:pnsh64 のビルドと試験 5/5 |
| CMake/Ninja(`build-cmake-wg.sh sim:nsh`、同じ木) | **PASS** |
| 文書(`32282699ad`、python 3.10、`pipenv sync && pipenv run make html`、upstream の `doc.yml` と同じ手順) | **build succeeded**(`-W` で警告 0) |
| PR-C の修正前後(`verify-prc-before-after.sh`、sim:nsh + CRYPTO + ALGTEST、`-Werror`) | 修正後 `crypto test OK`。KAT はそのまま `chachapoly.c` だけ `cc6d5de3c5` に戻すと `Failed chacha20poly1305 encrypt #1` / `crypto test failed` |
| PR-N の前後(apps `ef381fa27..359a94fb1` に checkpatch) | `cc6d5de3c5` の tools では `wg_x25519.c/.h` に nxstyle の指摘 448 件、`ad33cca335` の tools では 0 件(残るのは未署名の `Missing Signed-off-by` だけ) |

RISC-V の容器(`wgk:2612-rv`)には `curl` と `unzip` が無く、rv-virt が使う openamp(libmetal / open-amp `v2025.10.0`)の取得で落ちる。ホストで zip を取って `/opt/dlcache/` に置き、それを返すだけの `curl` と、python の `zipfile` で展開する `unzip` を `/usr/local/bin/` に置いて回した。コードには関係しない。

### 8.3 まだやっていないこと

- 署名(`Signed-off-by:`、`Assisted-by:`)と、その後の G5(ESP32-S3 と Spresense の実機ログ)

## 9. 署名した候補 `pr-2612s/*`(2026-12-31)

### 9.1 何を変えたか

NXDoom の PR(apache/nuttx-apps#3869、apache/nuttx#20774)で受けた指摘を、同じ指摘を受けないように先に当てた。指摘の一覧は [nuttx-review-lessons](#93-nxdoom-の指摘との照合)。

- **`pr-2612c/*`**(未署名): `pr-2612b` のドライバのコミットから、試験専用の Kconfig 3 つ(`NET_WIREGUARD_DEBUG_TAI64N` / `_STOP_STALL` / `_TX_STALL`、ヘルプに「Never enable in a real build」)とそのコードを抜いた。sim の回帰試験 2 本(`verify-sim-wg-reboot.py`、`verify-sim-wg-stop-recovery.sh`)が使うので、fork だけの 1 コミット `pr-2612c/test-hooks`(`d22c6aea69`)として上に残した
- 1 行の包み関数 `wg_zero()` / `wg_equal()` をやめて、libc の `explicit_bzero()` / `timingsafe_bcmp()` を直接呼ぶ
- `wg_sign_message()` の引数を `FAR void *` にして、呼び出し側のキャスト 2 つを消した
- apps: 鍵の base64 を自前で持つ理由をコメントに書いた(netutils/codecs の `base64_decode()` は不正な文字を 0 にしてしまう)
- **`pr-2612s/*`**: 上の木はそのままで、全コミットに `Assisted-by: Claude:claude-opus-5-5` と `Signed-off-by: satoru akita <...>` を付けた(NXDoom と同じ形。`Co-Authored-By:` は付けない)。ベースは `cc6d5de3c5` のまま。upstream への rebase は出す直前に 1 回

| PR | ブランチ | コミット |
|---|---|---|
| PR-C | `pr-2612s/crypto-chachapoly` | `493c649c47` / `fd4780eb75` |
| PR-K1 | `pr-2612s/wireguard-driver` | `c3690b047f` / `3d48fa9d31` / `f194b9961f` driver / `8ad0ae1d56` sim / `1342b282aa` Documentation |
| PR-D | `pr-2612s/doc-system-wg` | `c963ad98c5` |
| PR-N | `pr-2612s/nxstyle-wg` | `6f55527767` |
| PR-K0 | `pr-2612s/rtc-tick-fallback` | `4f3a248fd1` |
| PR-L | `pr-2612s/esp32s3-usbserial-lowputc` | `0f40c4c3d7` |
| PR-R | `pr-2612s/netdev-default-router` | `8157cf04da`(2026-12-31 追加。証跡は [evidence/netdev-default-2026-12-31](evidence/netdev-default-2026-12-31/README.md)) |
| PR-A | apps `pr-2612s/system-wg` | `73c31191a` / `3c83e663b` |

すべて fork に push 済み。各 `pr-2612s` の木は、対応する未署名ブランチ(`pr-2612c` と、PR-N / PR-K0 / PR-L は元のブランチ)と**同一**(`git rev-parse <branch>^{tree}` で確認)。

### 9.2 検査結果

| 項目 | 結果 |
|---|---|
| `verify-pr-series.sh --require-signoff`(nuttx 6 系列、apps 2 コミットは PR-N の nxstyle で) | **全 PASS**(署名つき) |
| `pr-2612c` の `-Wno-cpp -Werror` ビルド(sim:wireguard を足したコミットと先端) | PASS |
| sim 一式(`pr-2612c/doc-system-wg` + apps `359a94fb1`) | **PASS: complete sim suite**(8 本 + publisher の 11 件) |
| ESP32-S3 実機(G5、署名した `c963ad98c5` + apps `3c83e663b`) | `wg0` RUNNING、ハンドシェイク、双方向の ping 損失 0。ログ: [evidence/g5-2026-12-31](evidence/g5-2026-12-31/esp32s3-g5.log) |
| Spresense 実機(G5) | **やっていない**。認証情報を焼き込んだイメージを作る必要があり、見送った。CONTRIBUTING が求める実機は 1 台以上なので ESP32-S3 で足りる |

RISC-V の KERNEL / PROTECTED と文書ビルドは `pr-2612b`(§8.2)で通したもの。`pr-2612c` での違いは、試験専用コードを抜いたことと、同じ働きの関数を直接呼ぶことだけ。

### 9.3 NXDoom の指摘との照合

| NXDoom で受けた指摘 | この系列 |
|---|---|
| `Co-Authored-By:` を外して(jerpelea) | 付けていない。`Assisted-by:` と `Signed-off-by:` だけ |
| 要らないキャストを消して | 残りのキャストは、netdev の構造体の型変換、`sockaddr`、キューの要素、文字列の試験ベクタで、どれも要る。要らなかった 2 つは消した |
| 使われないコード(`#if 0`)を消して | `#if 0` は無い。試験専用の Kconfig とコードは PR から抜いた |
| 既にある関数を使って | libc の関数を直接呼ぶようにした。base64 は既存のものが鍵の検査に使えない理由をコメントに書いた |
| CI の nxstyle を通して | checkpatch を各コミットで通した(上の表) |
| `tools/refresh.sh` で defconfig を正規化して | `./tools/refresh.sh --silent sim:wireguard` を `pr-2612s/wireguard-driver` で回して**差分なし** |
| 1 つの設定だけ文書に書くのは不揃い(書くなら全部、でなければ Kconfig のヘルプで) | `wireguard.rst` は新しいドライバの設定項目を**全部**(9 個)並べている。NXDoom は既存の多数の設定のうち 1 つだけ書いたのが指摘された。こちらは全部なので同じ指摘には当たらないと見ているが、削るかどうかは判断できる |
| マージの順番 | PR 本文に `depends-on:` を書き、順番(PR-C → PR-K1、PR-N → PR-A)を書いてある |

## 10. upstream の最新に載せ替えた候補 `pr-2701/*`(2026-12-31)

オーナーの問い「本家の最新に rebase するの、今では駄目なの」を受けて、§9.1 の「rebase は出す直前に 1 回」を前倒しした。実機が手元にあるうちに、載せ替えた後の実機ログを取るため。出す直前に upstream がまた進んでいれば、もう一度載せ替える。

### 10.1 ブランチと変更

nuttx `c00567aab3`(`cc6d5de3c5` から 422 コミット先)、apps `da8fe2368`(`ef381fa27` から 106 コミット先)の上。全コミット署名つきで fork に push 済み。`pr-2612s/*` はそのまま。

| PR | ブランチ | コミット |
|---|---|---|
| PR-C | `pr-2701/crypto-chachapoly` | `5db5be654a` / `4e4748a2e2` |
| PR-K1 | `pr-2701/wireguard-driver` | `746d653506` BLAKE2S(新規)/ `81e394bcca` / `7aa4b75a97` / `fadce2b109` driver / `e4e47561ea` sim / `630c8150fe` Documentation |
| PR-D | `pr-2701/doc-system-wg` | `98b968fe32` |
| PR-N | `pr-2701/nxstyle-wg` | `4e980f70d6` |
| PR-K0 | `pr-2701/rtc-tick-fallback` | `ff61561868` |
| PR-L | `pr-2701/esp32s3-usbserial-lowputc` | `24d860ff1e` |
| PR-R | `pr-2701/netdev-default-router` | `600ab95513` |
| PR-A | apps `pr-2701/system-wg` | `df143f3ec` / `3d1b0560a` |

upstream の変更に合わせて直したもの(詳しくは [evidence/rebase-2701](evidence/rebase-2701/README.md)):

| upstream の変更 | 影響 | 対応 |
|---|---|---|
| `c33c453645` !net: `CONFIG_NET_LL_GUARDSIZE` を消し、L2 ヘッダ長をリンクの種類から決める | `netdev_register.c` で衝突 | upstream が消した `llhdrlen` の行は消し、TUN / WireGuard の `#if` は残した。ドライバは `d_llhdrlen` を使っていない |
| `0e6a2d3759` / `f83d546c73` crypto: ソフトウェア暗号をライブラリごとに分割 | `CRYPTO_CURVE25519` が無くなり、`chachapoly.c` は `CRYPTO_SW_CHACHAPOLY`、`blake2s.c` は `CRYPTO_RANDOM_POOL` のときだけビルドされる。最初はリンクで落ちた | PR-K1 の先頭に `CRYPTO_SW_BLAKE2S` を足すコミット(`CRYPTO_RANDOM_POOL` はこれを `select`)。`NET_WIREGUARD` は `CRYPTO_SW_BLAKE2S` / `CRYPTO_SW_CHACHAPOLY` / `CRYPTO_SW_CURVE25519` を `select`。PR-C の試験は `#ifdef CONFIG_CRYPTO_SW_CHACHAPOLY` の中へ |
| `a914dc4bbe`、`dc6d429cb9`、`eef57141c8`、`4e8f73ceff`(UDP とキャリアの変更) | wg0 が内部で使う UDP の通り道 | 衝突なし。sim 一式と実機で確認 |

### 10.2 検査結果

| 項目 | 結果 |
|---|---|
| `verify-pr-series.sh --require-signoff`(PR-C 2、PR-K1 6、PR-D 1、PR-N 1、PR-K0 1、PR-L 1、PR-R 1、apps 2) | **PASS**: series shape, per-commit patch checks, messages and sign-offs |
| sim:wireguard 先端の `-Werror` ビルド、`tools/refresh.sh` | PASS、defconfig の差なし |
| sim 一式 `verify-sim-wg-suite.sh` | **PASS: complete sim suite** |
| コミットごとのビルド(`-Wno-cpp -Werror`) | **9/9 PASS**(PR-C 2、PR-K1 6、PR-D 1。PR-K1 の途中までは sim:nsh + 暗号、ドライバのコミットは先端の sim:wireguard の defconfig) |
| RISC-V BUILD_KERNEL `rv-virt:knetnsh64`(1 CPU)+ `verify-knetnsh-wg.sh` | **PASS**(Linux の WireGuard とハンドシェイク、flood と再設定と down/up の後に復旧) |
| RISC-V BUILD_KERNEL `rv-virt:knetnsh64_smp`(4 CPU) | **PASS**(同上、4 CPU) |
| RISC-V BUILD_PROTECTED `rv-virt:pnsh64`(`build-pnsh-wg.sh` + `verify-pnsh-wg.sh` を 5 回) | **5/5 PASS** |
| CMake/Ninja(`build-cmake-wg.sh sim:nsh`) | **PASS**(`wireguard.c.o` `wg_crypto.c.o` `wg_noise.c.o` `wg_tai64n.c.o` `wg_main.c.o`) |
| 文書(python 3.10、`pipenv sync && pipenv run make html`、`-W`) | **upstream 側の理由で FAIL**: `-W` のもとで `Documentation/ReleaseNotes/NuttX-13.2.0.md:document isn't included in any toctree`。upstream が足したリリースノートで、この系列は触っていない。止まったのは全文書を読み終えた後の整合性の検査で、`wireguard.rst` と `wg` の文書を読む段階では警告なし。`pr-2612b` では警告 0(§8.2) |
| PR-C の修正前後(`verify-prc-before-after.sh`、`CRYPTO_SW_CHACHAPOLY` を足した) | 修正後(`4e4748a2e2`)`crypto test OK`。KAT はそのまま `chachapoly.c` だけ `c00567aab3` に戻すと `Failed chacha20poly1305 encrypt #1` / `crypto test failed` |
| ESP32-S3 実機(`98b968fe32` + PR-R = `b402b0e5e6`、apps `3d1b0560a`) | **トンネル確立、双方向 ping 5/5、wg0 が UP のまま 8.8.8.8 へ 5/5**。ログ: [evidence/rebase-2701/esp32s3.log](evidence/rebase-2701/esp32s3.log) |

### 10.3 まだやっていないこと

- PR-K0: 修正ありの冷えた起動は `ff61561868` で NSH まで起動した([evidence/rebase-2701/spresense-k0-coldboot.log](evidence/rebase-2701/spresense-k0-coldboot.log))。修正なしの側は新しい土台では取り直していない(§8.2 のログを使う)。
- PR-L: `24d860ff1e` を足した ESP32-S3 のイメージで `/proc/mempool` の表がコンソールに出た([evidence/rebase-2701/esp32s3-lowputc.log](evidence/rebase-2701/esp32s3-lowputc.log))。
