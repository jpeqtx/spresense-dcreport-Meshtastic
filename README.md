# SPRESENSE × XIAO ESP32S3 災危通報 LoRa 送信ファームウェア

準天頂衛星みちびき（QZSS）の L1S 信号による災害・危機管理通報（災危通報）を SPRESENSE で受信し、XIAO ESP32S3 から Meshtastic 互換の LoRa で送信する、2つのファームウェアの統合環境です。

- MT43（災危通報）：気象庁防災情報の全12カテゴリ
- MT44（災危通報（拡張）／DCX）：Jアラート、Lアラート、自治体送信情報、海外組織情報
- LoRa 送信（Meshtastic 互換、LongFast、923.375 MHz、チャンネル「DCR」）と、Meshtastic ブローカへの MQTT 直接送信に対応

English version: [README.en.md](README.en.md)

## ⚠ 警告：電圧レベルの変換が必須です（破損のおそれ）

**SPRESENSE の UART（Serial2）は 1.8V 系、XIAO ESP32S3 は 3.3V 系です。レベル変換なしに直結すると、電圧超過で SPRESENSE のチップセットを破損するおそれがあります。**

- XIAO（3.3V）の TX を SPRESENSE の RX にそのまま入れると、1.8V を超える電圧がかかります。これが破損する方向です。
- 逆方向（SPRESENSE 1.8V → XIAO 3.3V）も、変換なしでは相手の HIGH 判定レベルに届かず、正しく読めません。
- **両方向ともレベル変換が必要です。** 本リポジトリでは、実証済みの変換回路（後述）を前提とします。市販の双方向レベル変換モジュールを使う場合も、1.8V 側の電圧を必ず確認してください。

## 構成

| ファームウェア | 書き込む基板 | 役割 |
|---|---|---|
| `DcReportReceiverUart` | SPRESENSE メインボード | 受信専用。受信した全フレームを標準センテンス `$QZQSM`（IS-QZSS-DCR-017 4.3）の形で Serial2（UART）と USB へそのまま出力する。デコードはしない |
| `DcReportManagerTx` | XIAO ESP32S3 ＋ Wio-SX1262 | `$QZQSM` を受けてデコード、重複判定、送信管理を行う。LoRa 送信と MQTT 直接送信、定時再送、OTA 書き換え、フラッシュログに対応する |

受信と送信を基板ごとに分担することで、受信側が送信処理に引きずられません。SPRESENSE は受信したフレームを加工せずに流すだけです。

## 特徴（DcReportManagerTx）

- 重複判定は内容キー方式（MT43 は末尾の送信カウンタ4ビットをマスク）。有効期間はカテゴリ別（緊急地震速報5分、震源・震度2時間、台風3時間、その他24時間）
- 送信は優先度付きキュー。同じ災害イベントの続報（地震系・津波系）はグループ化して隣り合わせて送り、定時再送も初出の順序を保つ
- 緊急度の高い電文（MT44 全般、MT43 の最優先区分、緊急地震速報）は、送信中のジョブをパートの切れ目で中断して割り込み送信し、終わったら元のジョブを再開する
- 定時再送：衛星が発出し続けている警報を、0時・6時・9時・12時・15時・18時・21時（日本時間）に送り続ける。重複判定が止んだら送るのをやめる
- フラッシュログは上限到達時に旧世代ファイルへ世代交代し、直近2世代（合計最大約512KB）を保持する
- 警報出力（D1）：優先度の高い通報で10秒間オン。訓練・試験（Rc=7）では鳴らない
- 状態表示 LED 3個（後述）
- Wi-Fi 経由の OTA 書き換えに対応。Wi-Fi 設定時は Meshtastic ブローカ（mqtt.meshtastic.org、1883番、平文）へも直接送信する。災危通報は公開情報のため平文送信としている

## 必要なもの

### 基板

- SPRESENSE メインボード（CXD5602PWBMAIN1）。内蔵チップアンテナで L1S を受信できる
- Seeed Studio XIAO ESP32S3 ＋ Wio-SX1262（Meshtastic Developer Kit）

### レベル変換回路の部品

- 2N2222 ×2
- 抵抗：10kΩ ×2、4.7kΩ ×2、1kΩ ×2
- LED とその抵抗（任意）：緑・赤は 100Ω、青は 220Ω

## 配線とレベル変換

| SPRESENSE（JP1） | 方向 | XIAO ESP32S3 |
|---|---|---|
| 2番＝D1（UART2 TX） | → 変換回路（方向1）→ | D7（RX） |
| 3番＝D0（UART2 RX） | ← 変換回路（方向2）← | D6（TX） |
| 1番＝GND | ― | GND（共通） |

通信は 115200 bps、8N1 です。電源は各基板の USB から別々に取ります。GND は必ず共通にしてください。

![レベル変換回路図](docs/level-shifter-circuit.svg)

- 方向1（SPRESENSE → XIAO、1.8V → 3.3V）：2N2222 の2段反転。ベース抵抗 R1・R3＝10kΩ、プルアップ R2・R4＝4.7kΩ。+3.3V レールは XIAO の 3V3 ピンから供給する。1.8V 電源レールは不要
- 方向2（XIAO → SPRESENSE、3.3V → 1.8V）：抵抗分圧。R5・R6＝1kΩ同値で中点 1.65V
- 2N2222 の足は、平らな面を手前にして左から E・B・C（一般的な配置。実物はデータシートで確認すること）

### LED（XIAO 側、任意）

| 色 | 接続 | 意味 | 抵抗 |
|---|---|---|---|
| 緑 | D0 | SPRESENSE からのデータ受信 | 100Ω |
| 青 | D3 | 通常送信（優先度なし） | 220Ω |
| 赤 | D2 | 優先送信（優先度付き） | 100Ω |

- 緑：SPRESENSE からデータが届いている間は点灯します。リンク未確立の間は2秒周期で短く点滅し、リンクが確立してデータが来ていない間は消灯します。
- 青：優先度のない送信で、電波が出ている間だけ点灯します。対象は、MT43 の通常区分（通報区分 Rc=3 以降。訓練・試験の Rc=7 を含む）の通報、定時ハートビート（DCR STATUS）、NodeInfo、USB コマンドの test と send（任意メッセージ）、ファームウェア更新告知と、それらの再送です。
- 赤：優先度付きの送信で点滅します。送信中は点灯し、最後のパートの後も0.25秒周期の点滅を10秒間続けます。対象は次のとおりです。
  - 優先度2：MT44（Lアラート）の全部、MT43 で通報区分 Rc=1 の通報、MT43 の緊急地震速報（Dc=1。Rc の値によらない）
  - 優先度1：MT43 で通報区分 Rc=2 の通報（緊急地震速報の区分を除く）
  - これらの再送も同じ優先度で送られ、赤が点滅します

抵抗はピンと長い足（＋）の間に入れ、短い足（−）は GND レールへ接続します。

## ソフトウェア

### SPRESENSE 側（DcReportReceiverUart）

- Arduino SPRESENSE ボードパッケージ（3.4.7 で確認）
- 追加ライブラリは不要（GNSS ライブラリはボードパッケージ付属）

### XIAO 側（DcReportManagerTx）

- esp32 ボードパッケージ 4.0.0、ボードは XIAO_ESP32S3 を選択
- ボード設定：PSRAM「Disabled」、USB CDC On Boot「Enabled」、Partition Scheme「Default 8MB」相当
- 追加ライブラリ：

| ライブラリ | バージョン | 備考 |
|---|---|---|
| RadioLib | 7.8.1 | 8.0 ではコンパイルできません（SX1262 の `begin()` の仕様変更のため） |
| QZSSDCX | 1.0.0 | MT44（DCX）のデコード用。API の利用のみ |

- QZQSM ライブラリは、ローカルパッチを加えた形で `DcReportManagerTx` フォルダに同梱しています（詳細は同フォルダの `PATCH-NOTES.md`）。ライブラリマネージャからの導入は不要です

### Wi-Fi 設定

`DcReportManagerTx/wifi_config.h` に自分の SSID とパスワードを書き込みます。同梱のファイルは空のテンプレートです。**記入済みのファイルを公開しないでください。** Wi-Fi を設定しなくても LoRa 送信は動作します（MQTT と OTA が無効になるだけです）。

## 使い方

### DcReportReceiverUart（SPRESENSE 側、USB シリアル）

- `help`：コマンド一覧
- `status`：衛星・位置ブロックを1回表示
- `serial2 on` / `serial2 off`：UART 出力の切り替え（デフォルト on）
- `satellites period <秒>`：周期ブロックの間隔

L1S フレームが15分来なければ、受信沈黙の警告を表示します。

### DcReportManagerTx（XIAO 側、USB シリアル）

- `stat`：稼働時間、リンク状態、抑制・送信・MQTT の各カウンタを表示
- `log`：フラッシュログを表示（旧世代→現行の順）。`log clear` で消去
- `resend`：定時再送と同じ再送を手動で実行
- `hb`：ハートビート（定時枠の処理）を手動で実行
- `name`：NodeInfo を即時送信
- `test` / `mqtt` / `alarmtest`：送信・MQTT・警報出力のテスト
- `all on` / `all off`：重複判定をバイパスして全て転送するモード
- `sim`：シミュレーション関連のコマンド
- `send <text>`：任意の文を優先度なしで LoRa と MQTT へ送信
- `link`：SPRESENSE とのリンク状態を表示

#### Telnet コンソール（Wi-Fi 経由、v1.10 以降）

USB シリアルと同じコマンド一式を、Wi-Fi 経由の Telnet（ポート 23）でも使えます。送信ログなどのイベント行もそのまま流れます。同時接続は1つだけです。合言葉は付けていないので、自宅 LAN の中だけで使う前提です。

付属の `dcr-console.py`（Windows 用、Python 3）は、そのまま受信機につなぐクライアントです。

    py dcr-console.py

接続先は既定で 192.168.10.101 です。変える場合は `py dcr-console.py <IPアドレス>` とします。

## 仕様と参考資料

- IS-QZSS-DCR-017（災危通報の仕様、MT43）
- IS-QZSS-DCX-004（災危通報（拡張）の仕様、MT44 と CAMF）
- IS-QZSS-L1S-009（L1S 信号の仕様）

いずれも内閣府みちびき公式サイトの「パフォーマンススタンダード及びユーザインタフェース仕様書」ページで公開されています。

災危通報は L1S 信号（250 bps）で、4秒間隔で MT43 か MT44 のどちらか一方が配信されます。配信情報が無い時はヌルメッセージ（MT63）や DCX の空メッセージが流れます。

## 関連リポジトリ

SPRESENSE 単独で動作する版（USB シリアルでスマホのシリアルモニタに日本語表示）は、別リポジトリで公開しています。

- [spresense-dcreport-monitor](https://github.com/jpeqtx/spresense-dcreport-monitor)：SPRESENSE 単体モニタ `DcReportMonitorAll`

## ライセンス

このファームウェア自体は MIT License です（[LICENSE](LICENSE)）。

QZQSM ライブラリは BSD 3-Clause License（Copyright (c) 2019, baggio63446333）で、`DcReportManagerTx` フォルダに同梱しています。QZSSDCX ライブラリは MIT License（Copyright (c) 2024 Switch Science）で、API の利用のみです。詳細は [NOTICE.md](NOTICE.md) を参照してください。
