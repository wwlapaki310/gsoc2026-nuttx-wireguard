# 本家に出す準備の現状(ここだけ見ればよい)

最終更新: 2026-12-31。追跡 Issue は #23。

## 一言で

出す PR は 8 本です。全部 **署名つきで fork に揃っています**。2026-12-31 に upstream の最新(nuttx `c00567aab3` / apps `da8fe2368`)へ載せ替えて `pr-2701/*` にしました。載せ替えた後の検査と実機ログ(ESP32-S3)もあります([evidence/rebase-2701](evidence/rebase-2701/README.md))。本家(apache/*)には**何も出していません**。出すかどうか、いつ出すかは、オーナーが決めます。

## 全体像(初めて読む人向け)

本家に入れたいのは「NuttX で WireGuard が使えるようになること」です。そのために出すものは、役割で 3 つに分かれます。

1. **WireGuard そのもの(3 本)**
   - PR-K1: カーネルの中の `wg0` デバイス。2026-12 に upstream が暗号をアルゴリズムごとに選ぶ形に分けたので、BLAKE2s だけを選べるようにする小さなコミットを先頭に足した(6 コミット)
   - PR-A: それを設定する `wg` コマンド
   - PR-D: `wg` コマンドの説明書
2. **WireGuard を入れるために、先に直しておく本家の部品(2 本)**
   - PR-C: 暗号の部品(ChaCha20-Poly1305)のバグ。これがあると、Linux などの普通の WireGuard 相手には最初の 1 パケットしか通らない。
   - PR-N: 書式検査ツールの設定。持ち込んだ暗号コードを検査から外す。これがないと、PR-A の自動検査が落ちる。
3. **作業の途中で見つけた、本家のバグの修正(3 本)**
   - PR-K0: Spresense が電源を入れても起動しない。
   - PR-L: ESP32-S3 の USB コンソールに、起動直後のメッセージが出ない。
   - PR-R: wg0 のようなデバイスが、インターネット向けの通信を横取りする。

   どれも WireGuard が無くても起きる問題なので、WireGuard とは関係なく、いつでも出せます。

矢印は「先に入っている必要がある」という意味です。

```mermaid
flowchart LR
  subgraph indep["いつでも出せる(独立したバグ修正)"]
    K0["PR-K0<br>Spresense 起動"]
    L["PR-L<br>ESP32-S3 コンソール"]
    R["PR-R<br>既定デバイスの選び方"]
  end
  C["PR-C<br>暗号の修正"] --> K1["PR-K1<br>wg0 デバイス"]
  dev["dev@ への相談"] --> K1
  K1 --> A["PR-A<br>wg コマンド<br>(nuttx-apps)"]
  N["PR-N<br>書式検査の設定"] --> A
  K1 --> D["PR-D<br>wg コマンドの説明書"]
  A -. 一緒に出す .- D
```

**なぜこの順番か**
- 本家のレビューでは、小さくて意図がはっきりした PR ほど早く通ります。そこで、独立した修正(K0、L、R、C、N)を先に出し、レビューする人に「この人の PR はきちんとしている」と知ってもらってから、大きな K1 を出します(2026-12-30 のオーナー判断)。
- **dev@** は、Apache NuttX の開発者向けメーリングリスト(dev@nuttx.apache.org)です。WireGuard のような大きな新機能は、PR の前にここで「こういうものを入れたい」と相談するのが作法です。K1 はその後に出します。
- PR-A は、K1 が決めるカーネルとのやりとりの形(ioctl)を使います。だから K1 の後になります。PR-N が入っていないと、A の自動検査が落ちます。
- PR-D は nuttx 側の説明書ですが、説明しているのは nuttx-apps 側のコマンドなので、A と一緒に出します。
- PR-R が入る前に K1 だけが入った場合でも、`CONFIG_NET_ROUTE` を有効にして経路を設定すれば同じ問題は避けられます。

**名前の付け方**: K = Kernel(nuttx 本体)、A = Apps(nuttx-apps)、D = Documentation、C = Crypto、N = Nxstyle(書式検査)、L = Lowputc(低レベル出力)、R = Router(既定デバイス)。K0 は「K1 より前に出す小さなカーネル修正」という意味です。

## 出す PR と順番

小さく独立したものから出す(2026-12-30 のオーナー判断)。「順」が同じものは、どれから出してもかまいません。

| 順 | PR | 内容 | ブランチ(fork、署名つき) | 依存 | 状態 |
|---|---|---|---|---|---|
| 1 | PR-K0 | Spresense が電源投入時に止まる(#9)の修正 | `pr-2701/rtc-tick-fallback` | なし | 出せる。修正前後のログあり |
| 1 | PR-L | ESP32-S3 の USB コンソールに低レベル出力を出す | `pr-2701/esp32s3-usbserial-lowputc` | なし | 出せる |
| 1 | PR-R | wg0 などルータの無いデバイスが、サブネット外の通信を持っていかないように(`netdev_default()`) | `pr-2701/netdev-default-router` | なし | 出せる。修正前後のログあり(2026-12-31 追加) |
| 2 | PR-C | ChaCha20-Poly1305 の nonce の位置の修正 + 試験ベクタ | `pr-2701/crypto-chachapoly` | なし | 出せる。修正前後のログあり |
| 2 | PR-N | nxstyle が持ち込んだ X25519 を検査しないように | `pr-2701/nxstyle-wg` | なし | 出せる |
| 3 | PR-K1 | WireGuard のデバイス本体(6 コミット) | `pr-2701/wireguard-driver` | PR-C、dev@ | dev@ の後 |
| 4 | PR-A | `wg` コマンド(nuttx-apps) | apps `pr-2701/system-wg` | PR-K1、PR-N | PR-K1 の後 |
| 4 | PR-D | `wg` コマンドの文書 | `pr-2701/doc-system-wg` | PR-K1 のマージ | PR-A と一緒 |

PR の本文(貼り付け用、英語): [pr-drafts.md](pr-drafts.md)。dev@ の草稿: [dev-list-proposal.md](dev-list-proposal.md)。

## PR ではなく「報告」だけするもの(候補)

途中で見つけた本家の問題のうち、修正の PR までは用意していないものです。報告(issue)の草稿があるものもあります。どれも、出すかどうかはオーナーが決めます。

| 何が | どう困るか | 草稿・記録 | 状態 |
|---|---|---|---|
| master の TCP が遅い(`24457324fd`、#22089 の送信バッファ既定値) | IOB の少ないボード(ESP32-S3 など)で、TCP の送信速度が半分になる。WireGuard とは無関係 | [tcp-default-sndbuf-regression-draft.md](tcp-default-sndbuf-regression-draft.md) | 草稿あり |
| `netutils/ntpclient` が ±2³¹ 秒(約 68 年)を超えるずれを直せない | 時計が大きく狂ったボードは直らない。1970 年から始まるボードは 2038 年以降に時刻を合わせられない | [esp32s3-clock-2026-12-31](../measurements/esp32s3-clock-2026-12-31/README.md) | 記録のみ |
| ESP の RTC 時刻(`rtc_time_us`)が巨大な値に壊れる | 時計が 44763 年から始まる。きっかけは未証明。ESP-IDF と同じコードなので、報告先は Espressif | 同上 | きっかけの再現が先 |
| Spresense の Wi-Fi(GS2200M、usrsock)の ioctl の不具合 2 つ | wg0 のような 2 つ目のデバイスと一緒に使うと困る | [gs2200m-usrsock-issue-draft.md](gs2200m-usrsock-issue-draft.md) | 草稿あり(2026-09) |

## 文書の地図(どれを読めばよいか)

- **今の状況と判断すること**: この STATUS.md と #23。
- **PR に貼る本文(英語)**: [pr-drafts.md](pr-drafts.md)
- **dev@ に送るメールの草稿**: [dev-list-proposal.md](dev-list-proposal.md)
- **検査の詳しい結果、ブランチと SHA の一覧**: [submission-checklist.md](submission-checklist.md) の §9
- **修正前後のログ**: [evidence/](evidence/) の下
- **測定(性能・連続運転・時計)**: [../measurements/](../measurements/) の下
- **古い計画や記録(履歴)**: `merge-strategy.md`、`remaining-work.md`、`handoff.md`、`in-kernel-plan.md`、`in-kernel-status.md`、`upstream-strategy.md` など。中に「これが正本」と書いてあっても、2026-12-31 時点ではこの STATUS.md が優先です。

## オーナーが決めること

1. **dev@ に送るか、いつ送るか。** 草稿は最新の状態にしてあります。メンターに先に見せる前提です。
2. **出す時期。** 出す直前に、upstream の最新に 1 回だけ rebase して、検査をやり直します(その手順はこちらでやります)。
3. **Codex を使ったか。** 古い記録に Codex の名前があります。使っていたなら、`Assisted-by: Codex:<モデル>` の行を足します。今の署名は Claude の 1 行だけです。
4. **PR-R(`netdev_default()` の変更)を出すか。** wg0 が UP の間、サブネット外の通信がすべて wg0 に流れていた件の根本対策。ドライバではなく NuttX 本体の、既定デバイスの選び方を変える: ルータを持つデバイスを優先し、無ければ従来どおり。ESP32-S3 で修正前 0/5 → 修正後 5/5(8.8.8.8、wg0 は RUNNING)、sim 一式も通った。既定デバイスの選び方が変わるので、レビューで意見が出る可能性はある(本文の Impact に書いた)。
5. (任意)`wireguard.rst` は設定項目を全部並べています。NXDoom では「1 つだけ書くなら Kconfig のヘルプで十分」という指摘でした。全部なので当たらないと見ていますが、削ることもできます。

## 確かめたこと

| 何を | 結果 | 詳しく |
|---|---|---|
| 各コミットの checkpatch(署名必須)、`pr-2701` | 全 PASS | [checklist §10.2](submission-checklist.md)、[evidence/rebase-2701](evidence/rebase-2701/README.md) |
| sim の試験一式(Linux の WireGuard 相手)、`pr-2701` | PASS | 同上 |
| コミットごとの `-Werror` ビルド、`pr-2701` | 9/9 PASS | 同上 |
| RISC-V の KERNEL(QEMU、Linux の WireGuard 相手)、`pr-2701` | PASS。SMP / PROTECTED / CMake は実行中 | 同上 |
| RISC-V の SMP / PROTECTED、CMake、`pr-2612b` | PASS | [§8.2](submission-checklist.md) |
| 文書ビルド | `pr-2612b` は警告 0。`pr-2701` は upstream 自身のリリースノートが toctree に無いせいで落ちる(こちらの文書は警告なし) | 同上 |
| ESP32-S3 実機、`pr-2701` + PR-R | トンネル確立、双方向 ping 5/5、wg0 が UP のまま 8.8.8.8 にも 5/5 | [evidence/rebase-2701](evidence/rebase-2701/esp32s3.log) |
| ESP32-S3 実機、`pr-2612s` | トンネル確立、双方向 ping 損失 0 | [evidence/g5-2026-12-31](evidence/g5-2026-12-31/esp32s3-g5.log) |
| ESP32-S3 の 37 分連続運転 | 停止・再起動 0、ヒープ一定 | [soak-2026-12-30](../measurements/soak-2026-12-30/README.md) |
| Wi-Fi の切断(30 秒・240 秒、切断と ifdown) | 4 通りとも復帰。wg0 は再接続から 26〜40 秒 | 同上 |
| Spresense の 35 分連続運転 | 再起動 0、ping 損失ほぼ 0 | 同上 |
| PR-K0 の修正前後(電源の入れ直し) | 修正なしは止まり、修正ありは起動 | [evidence/rtc-coldboot-2026-12-30](evidence/rtc-coldboot-2026-12-30/README.md) |
| NXDoom の PR で受けた指摘の再発防止 | 当てはまるものを直した | [§9.3](submission-checklist.md) |

やっていないこと: Spresense で署名した SHA の実機ログ(Wi-Fi の認証情報を焼き込む必要があるので見送り。実機は 1 台以上あればよい)。

## 性能について(オーナーの問い「この数値は妥当? 改善見込みは?」への答え)

- 数値は **ESP32-S3 1 台、AP 1 台、PC 1 台での参考値**です。PR にもそう書いています。TCP は wlan0 2.95 / wg0 1.59 Mbit/s です。
- **一番重いのは、暗号化した UDP をもう一度ネットワークスタックに通して送るところ**(全体の 37 %)です。暗号化は 11 %、コピーは 3 % でした。
- 改善するなら、ソケットを通さずに外側のデバイスへ直接渡す形(Linux の `udp_tunnel_xmit_skb()` と同じ考え方)です。設計の変更なので、マージの後の課題にしました。
- **Spresense では TCP の速度は測れない**(アプリの通信が wg0 を通らないため)。代わりに暗号の処理時間を ESP32-S3 と比べた: 1420 バイトの暗号化は Spresense 347 µs、ESP32-S3 370 µs で、ほぼ同じ(どちらも暗号だけなら約 32 Mbit/s)。暗号はどちらのボードでも速度を決めていない。[spresense-crypto-2026-12-31](../measurements/spresense-crypto-2026-12-31/README.md)
- 詳しく: [esp32s3-wg-prof-2026-12-31](../measurements/esp32s3-wg-prof-2026-12-31/README.md)、[esp32s3-wg-perf-2026-12](../measurements/esp32s3-wg-perf-2026-12/README.md)

## 知っておくとよいこと

- **ESP32-S3 の時計が 44763 年になる件は、原因がわかった**([esp32s3-clock-2026-12-31](../measurements/esp32s3-clock-2026-12-31/README.md))。WireGuard の外の問題で、PR には影響しない。
  - リセットしても消えない RTC メモリの時刻 (`rtc_time_us`) が、約 1.35×10¹⁸ µs に壊れている。NuttX はリセットのたびにこの値から時計を始める(`date -s` や NTP で合わせた時刻はリセットで消える)。NTP クライアントは秒のずれを 32 ビットでしか足さないので、2³² 秒の倍数のずれは直せず、時計は「本当の時刻 + 314×2³² 秒」= 44763 年になる。
  - 壊れたきっかけは未証明。12-30 の 16:30〜18:00 JST ごろ、RTC カウンタだけが 0 から始まり直し、引き算が負に回り込んだと考えると数値が合う。
  - 直し方: ボードの電源を完全に切る(USB を数秒抜く)。2026-12-31 に実施して、壊れた値が消えたことを確かめた(起動直後の RTC 時刻 12 秒、1970 年から開始)。PC の WireGuard トンネルは、それまでに 44763 年のハンドシェイクを受けていれば、もう一度動かし直す。
  - 本家に報告できそうなこと(出すかどうかはオーナーが判断): `netutils/ntpclient` が ±2³¹ 秒を超えるずれを直せない(1970 年から始まるボードは 2038 年以降も同じ)。
- Spresense(usrsock)では、アプリのソケットは wg0 を通りません。ICMP など、カーネルが自分で返すものだけが通ります。ドライバの文書に書きました。
- master の TCP が遅いのは WireGuard ではなく upstream の `24457324fd`(#22089、送信バッファの既定値)が原因です。報告の草稿は [tcp-default-sndbuf-regression-draft.md](tcp-default-sndbuf-regression-draft.md) にあります。

## ブランチの関係(fork)

- `pr-2701/*` が出すもの(署名つき、nuttx `c00567aab3` / apps `da8fe2368` の上、2026-12-31)
- `pr-2612s/*` は 1 つ前の署名つき候補(nuttx `cc6d5de3c5` の上)。消さずに残しています。中身の違いは [evidence/rebase-2701](evidence/rebase-2701/README.md) の「upstream の変更に合わせて直したもの」
- `pr-2612c/*` は同じ木で未署名のもの。`pr-2612c/test-hooks` は sim の回帰試験が使う試験専用のコードで、**fork だけに置き、出さない**
- `pr-2612b/*`、`pr-2612/*` は古い候補。履歴として残しています
