# SPRESENSE × XIAO ESP32S3 — DC Report LoRa transmitter firmware

An integrated pair of firmware sketches that receive QZSS (Michibiki) L1S disaster and crisis management reports (DC Report) on a SPRESENSE main board and transmit them from a XIAO ESP32S3 in Meshtastic-compatible LoRa format.

- MT43 (DC Report): all 12 categories of JMA disaster prevention information
- MT44 (DC Report Extended / DCX): J-ALERT, L-ALERT, municipality messages and messages from organizations outside Japan
- LoRa transmission (Meshtastic-compatible, LongFast, 923.375 MHz, channel "DCR") plus direct publishing to the Meshtastic MQTT broker

Japanese version: [README.md](README.md)

## ⚠ Warning: voltage level conversion is mandatory (damage risk)

**The SPRESENSE UART (Serial2) is a 1.8 V interface; the XIAO ESP32S3 is 3.3 V. Connecting them directly can destroy the SPRESENSE chipset by overvoltage.**

- Feeding the XIAO's 3.3 V TX into the SPRESENSE RX applies more than 1.8 V. This is the direction that destroys the board.
- The other direction (SPRESENSE 1.8 V → XIAO 3.3 V) also fails without conversion: 1.8 V does not reach the receiver's HIGH threshold.
- **Both directions must be level-converted.** This repository assumes the proven conversion circuit described below. If you use a commercial bidirectional level-shifter module instead, always verify the voltage on the 1.8 V side.

## Configuration

| Firmware | Board | Role |
|---|---|---|
| `DcReportReceiverUart` | SPRESENSE main board | Reception only. Outputs every received frame, unmodified, as standard `$QZQSM` sentences (IS-QZSS-DCR-017 §4.3) to Serial2 (UART) and USB. No decoding |
| `DcReportManagerTx` | XIAO ESP32S3 + Wio-SX1262 | Receives `$QZQSM` sentences and performs decoding, duplicate suppression and transmission management: LoRa and direct MQTT transmission, scheduled re-broadcast, OTA updates and a flash log |

Splitting reception and transmission across two boards keeps reception free of transmission work. The SPRESENSE only forwards received frames.

## Features (DcReportManagerTx)

- Duplicate suppression by content key (for MT43, the 4-bit transmission counter at the tail is masked). Validity periods are per category (earthquake early warning 5 min, epicentre / seismic intensity 2 h, typhoon 3 h, everything else 24 h)
- Priority transmission queue. Follow-up reports of the same event (earthquake family, tsunami family) are grouped and sent adjacently, and scheduled re-broadcasts keep first-seen order
- High-urgency messages (all MT44, the highest MT43 report class, and earthquake early warnings) preempt the job currently being sent at a part boundary; the interrupted job resumes afterwards
- Scheduled re-broadcast: alerts the satellite keeps transmitting are re-sent at 00, 06, 09, 12, 15, 18 and 21 JST. Re-broadcast stops once duplicate detection stops
- The flash log rotates into a previous-generation file at its size limit, keeping the last two generations (about 512 KB in total)
- Alarm output (D1): on for 10 s for high-priority reports. Does not sound for training/test reports (Rc=7)
- Three status LEDs (see below)
- OTA firmware updates over Wi-Fi. With Wi-Fi configured, it also publishes directly to the Meshtastic broker (mqtt.meshtastic.org, port 1883, plaintext — DC Report is public information)

## What you need

### Boards

- SPRESENSE main board (CXD5602PWBMAIN1). Its built-in chip antenna can receive L1S
- Seeed Studio XIAO ESP32S3 + Wio-SX1262 (Meshtastic Developer Kit)

### Level-shifter parts

- 2N2222 × 2
- Resistors: 10 kΩ × 2, 4.7 kΩ × 2, 1 kΩ × 2
- LEDs and their resistors (optional): 100 Ω for green and red, 220 Ω for blue

## Wiring and level conversion

| SPRESENSE (JP1) | Direction | XIAO ESP32S3 |
|---|---|---|
| Pin 2 = D1 (UART2 TX) | → conversion circuit (direction 1) → | D7 (RX) |
| Pin 3 = D0 (UART2 RX) | ← conversion circuit (direction 2) ← | D6 (TX) |
| Pin 1 = GND | ― | GND (common) |

115200 bps, 8N1. Power each board from its own USB connection. GND must be common.

![Level shifter circuit](docs/level-shifter-circuit.svg)

- Direction 1 (SPRESENSE → XIAO, 1.8 V → 3.3 V): two-stage 2N2222 inverter. Base resistors R1 / R3 = 10 kΩ, pull-ups R2 / R4 = 4.7 kΩ. The +3.3 V rail is supplied from the XIAO's 3V3 pin. No 1.8 V rail is needed
- Direction 2 (XIAO → SPRESENSE, 3.3 V → 1.8 V): resistor divider, R5 / R6 = 1 kΩ each, midpoint 1.65 V
- 2N2222 pinout: with the flat face toward you, E · B · C from the left (common arrangement; verify against the datasheet of your part)

### LEDs (XIAO side, optional)

| Colour | Pin | Meaning | Resistor |
|---|---|---|---|
| Green | D0 | Data reception from the SPRESENSE | 100 Ω |
| Blue | D3 | Normal transmission (no priority) | 220 Ω |
| Red | D2 | Priority transmission | 100 Ω |

- Green: lit while data is arriving from the SPRESENSE. While the link is not established it blinks briefly every 2 s; once the link is up and no data is arriving it stays off.
- Blue: lit only while a transmission without priority is on the air. That covers MT43 reports in the normal classes (report classification Rc = 3 or higher, including training/test Rc = 7), the scheduled heartbeat (DCR STATUS), NodeInfo, the USB commands test and send (free-text message), the firmware-update announcement, and re-sends of any of these.
- Red: blinks for a transmission with priority. It is lit while transmitting and keeps blinking at a 0.25 s period for 10 s after the last part. The transmissions are:
  - Priority 2: every MT44 (L-Alert) message, MT43 reports with report classification Rc = 1, and the MT43 emergency earthquake report (Dc = 1, whatever the Rc)
  - Priority 1: MT43 reports with report classification Rc = 2 (except the emergency earthquake class above)
  - Re-sends of these go out at the same priority and blink the red LED again

Put the resistor between the pin and the long leg (+); the short leg (−) goes to the GND rail.

## Software

### SPRESENSE side (DcReportReceiverUart)

- Arduino SPRESENSE board package (verified with 3.4.7)
- No additional libraries (the GNSS library ships with the board package)

### XIAO side (DcReportManagerTx)

- esp32 board package 4.0.0, board: XIAO_ESP32S3
- Board settings: PSRAM "Disabled", USB CDC On Boot "Enabled", Partition Scheme equivalent to "Default 8MB"
- Additional libraries:

| Library | Version | Note |
|---|---|---|
| RadioLib | 7.8.1 | Does not compile against 8.0 (the SX1262 `begin()` signature changed) |
| QZSSDCX | 1.0.0 | For MT44 (DCX) decoding. Used through its API only |

- The QZQSM library is vendored, with a local patch, into the `DcReportManagerTx` folder (see `PATCH-NOTES.md` there). No library-manager installation is needed for it

### Wi-Fi settings

Write your SSID and password into `DcReportManagerTx/wifi_config.h`. The file in this repository is an empty template. **Never publish a filled-in copy.** LoRa transmission works without Wi-Fi (only MQTT and OTA are disabled).

## Usage

### DcReportReceiverUart (SPRESENSE side, USB serial)

- `help`: list commands
- `status`: print the satellite / position block once
- `serial2 on` / `serial2 off`: toggle UART output (default on)
- `satellites period <seconds>`: periodic block interval

If no L1S frame arrives for 15 minutes, a reception-silence warning is shown.

### DcReportManagerTx (XIAO side, USB serial)

- `stat`: uptime, link state, and the suppression / transmission / MQTT counters
- `log`: print the flash log (previous generation first). `log clear` erases it
- `resend`: run the same re-broadcast as the scheduled one, manually
- `hb`: run the heartbeat (scheduled slot) processing manually
- `name`: send NodeInfo immediately
- `test` / `mqtt` / `alarmtest`: transmission, MQTT and alarm-output tests
- `all on` / `all off`: bypass duplicate suppression and forward everything
- `sim`: simulation commands
- `send <text>`: send a free-text message with no priority to LoRa and MQTT
- `link`: show the link state with the SPRESENSE

#### Telnet console (over Wi-Fi, v1.10 and later)

The same commands as on USB serial are also available over Telnet on Wi-Fi (port 23). Event lines such as the transmission log flow to the console as they happen. Only one connection at a time. There is no password, so it is meant for use inside your own LAN only.

The bundled `dcr-console.py` (for Windows, Python 3) is a ready-made client for it:

    py dcr-console.py

It connects to 192.168.10.101 by default; pass another address as `py dcr-console.py <IP address>`.

## Specifications and references

- IS-QZSS-DCR-017 — DC Report specification (MT43)
- IS-QZSS-DCX-004 — DC Report Extended specification (MT44 and CAMF)
- IS-QZSS-L1S-009 — L1S signal specification

All are published on the official QZSS website (Cabinet Office, Japan) on the Performance Standard / Interface Specification download page.

DC Report is transmitted on the L1S signal (250 bps). Every 4 seconds, either one MT43 or one MT44 message is delivered. When there is no information to deliver, a null message (MT63) or an empty DCX message is transmitted instead.

## Related repository

A standalone SPRESENSE-only version (Japanese plain-text display on a smartphone serial monitor over USB) is published separately:

- [spresense-dcreport-monitor](https://github.com/jpeqtx/spresense-dcreport-monitor): the standalone monitor `DcReportMonitorAll`

## License

The firmware itself is released under the MIT License (see [LICENSE](LICENSE)).

The QZQSM library is under the BSD 3-Clause License (Copyright (c) 2019, baggio63446333) and is vendored in the `DcReportManagerTx` folder. The QZSSDCX library is under the MIT License (Copyright (c) 2024 Switch Science) and is used through its API only. See [NOTICE.md](NOTICE.md) for details.
