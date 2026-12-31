# 本家に出す準備の現状(ここだけ見ればよい)

最終更新: 2026-12-31。追跡 Issue は #23。

## 一言で

出す 7 本は、**署名つきで fork に揃っています**。検査と実機ログ(ESP32-S3)もあります。本家(apache/*)には**何も出していません**。出すかどうか、いつ出すかは、オーナーが決めます。

## 出す PR と順番

小さく独立したものから出す(2026-12-30 のオーナー判断)。

| 順 | PR | 内容 | ブランチ(fork、署名つき) | 依存 | 状態 |
|---|---|---|---|---|---|
| 1 | PR-K0 | Spresense が電源投入時に止まる(#9)の修正 | `pr-2612s/rtc-tick-fallback` | なし | 出せる。修正前後のログあり |
| 1 | PR-L | ESP32-S3 の USB コンソールに低レベル出力を出す | `pr-2612s/esp32s3-usbserial-lowputc` | なし | 出せる |
| 2 | PR-C | ChaCha20-Poly1305 の nonce の位置の修正 + 試験ベクタ | `pr-2612s/crypto-chachapoly` | なし | 出せる。修正前後のログあり |
| 2 | PR-N | nxstyle が持ち込んだ X25519 を検査しないように | `pr-2612s/nxstyle-wg` | なし | 出せる |
| 3 | PR-K1 | WireGuard のデバイス本体(5 コミット) | `pr-2612s/wireguard-driver` | PR-C、dev@ | dev@ の後 |
| 4 | PR-A | `wg` コマンド(nuttx-apps) | apps `pr-2612s/system-wg` | PR-K1、PR-N | PR-K1 の後 |
| 4 | PR-D | `wg` コマンドの文書 | `pr-2612s/doc-system-wg` | PR-K1 のマージ | PR-A と一緒 |

PR の本文(貼り付け用、英語): [pr-drafts.md](pr-drafts.md)。dev@ の草稿: [dev-list-proposal.md](dev-list-proposal.md)。

## オーナーが決めること

1. **dev@ に送るか、いつ送るか。** 草稿は最新の状態にしてあります。メンターに先に見せる前提です。
2. **出す時期。** 出す直前に、upstream の最新に 1 回だけ rebase して、検査をやり直します(その手順はこちらでやります)。
3. **Codex を使ったか。** 古い記録に Codex の名前があります。使っていたなら、`Assisted-by: Codex:<モデル>` の行を足します。今の署名は Claude の 1 行だけです。
4. **wg0 が UP の間、サブネット外の通信がすべて wg0 に流れる件(2026-12-31 に発見)をどう扱うか。** `CONFIG_NET_ROUTE` が無いと、NuttX は登録順で最初に UP になっているデバイスをデフォルトにする(`netdev_default()`)。wg0 は起動処理の途中で登録されるので、後から登録される Wi-Fi より前に並ぶ。ESP32-S3 では、wg0 を UP にすると NTP(216.239.35.12)にも 8.8.8.8 にも届かなくなり、`ifdown wg0` で届くようになった。案は 3 つ: (a) `wireguard.rst` に注意書きと `CONFIG_NET_ROUTE` での回避を書く(小さい。署名し直しが要る)、(b) ドライバが wgN を `wg up` のときに登録する(設計変更)、(c) PR の後に回す。おすすめは (a)。
5. (任意)`wireguard.rst` は設定項目を全部並べています。NXDoom では「1 つだけ書くなら Kconfig のヘルプで十分」という指摘でした。全部なので当たらないと見ていますが、削ることもできます。

## 確かめたこと

| 何を | 結果 | 詳しく |
|---|---|---|
| 各コミットの checkpatch(署名必須) | 全 PASS | [submission-checklist.md §9.2](submission-checklist.md) |
| sim の試験一式(Linux の WireGuard 相手) | PASS | 同上 |
| コミットごとの `-Werror` ビルド | PASS | 同上 |
| RISC-V の KERNEL / SMP / PROTECTED(QEMU) | PASS | [§8.2](submission-checklist.md) |
| CMake、文書ビルド | PASS | 同上 |
| ESP32-S3 実機、署名した SHA | トンネル確立、双方向 ping 損失 0 | [evidence/g5-2026-12-31](evidence/g5-2026-12-31/esp32s3-g5.log) |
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

- `pr-2612s/*` が出すもの(署名つき)
- `pr-2612c/*` は同じ木で未署名のもの。`pr-2612c/test-hooks` は sim の回帰試験が使う試験専用のコードで、**fork だけに置き、出さない**
- `pr-2612b/*`、`pr-2612/*` は古い候補。履歴として残しています
