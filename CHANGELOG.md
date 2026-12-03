# Changelog

## 2026-12-03 - 初公開

SPRESENSE と XIAO ESP32S3 の組み合わせで災危通報を LoRa 送信する統合環境として初公開。

- `DcReportReceiverUart` v1.0：SPRESENSE 側の受信専用ファームウェア。受信した全フレームを `$QZQSM` センテンスとして UART と USB へ出力する
- `DcReportManagerTx` v1.3：XIAO ESP32S3 側の管理・送信ファームウェア。デコード、重複判定（内容キー＋MT43カウンタマスク）、優先度付き送信キュー（同一イベントのグループ化、送信順序の確定、緊急電文の割り込み送信）、定時再送（0・6・9・12・15・18・21時 JST）、MQTT 直接送信、OTA 書き換え、フラッシュログ（2世代保持）に対応
- レベル変換回路図（docs/level-shifter-circuit.svg）を添付。抵抗値は当初の設計値（R1・R3＝10kΩ、R2・R4＝4.7kΩ、R5・R6＝1kΩ）
- Wi-Fi 設定は `wifi_config.h` に分離し、リポジトリには空のテンプレートのみを含む
