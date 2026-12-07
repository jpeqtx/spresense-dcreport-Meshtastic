#!/usr/bin/env python3
"""dcr-console.py - telnet console client for DcReportManagerTx (v1.10+).

Usage:
    py dcr-console.py [host] [port]

Defaults: host 192.168.10.101, port 23.

Type commands exactly as on the Arduino serial monitor and press
Enter (stat, link, mqtt, send <text>, ...). What you type is echoed
by the receiver itself, not locally, so the screen shows what the
receiver actually received. Ctrl-C or closing the window quits.
"""
import msvcrt
import socket
import sys
import threading
import time

host = sys.argv[1] if len(sys.argv) > 1 else "192.168.10.101"
port = int(sys.argv[2]) if len(sys.argv) > 2 else 23

sock = socket.create_connection((host, port))
sock.settimeout(0.2)
stop = False


def strip_iac(data):
    """Remove telnet IAC negotiation sequences from received bytes."""
    out = bytearray()
    i = 0
    while i < len(data):
        b = data[i]
        if b == 0xFF and i + 1 < len(data):
            cmd = data[i + 1]
            if cmd == 0xFA:  # SB ... IAC SE
                j = data.find(b"\xff\xf0", i)
                i = len(data) if j < 0 else j + 2
                continue
            i += 3 if 0xFB <= cmd <= 0xFE else 2
            continue
        out.append(b)
        i += 1
    return bytes(out)


def receiver():
    global stop
    while not stop:
        try:
            data = sock.recv(4096)
        except socket.timeout:
            continue
        except OSError:
            break
        if not data:
            break
        sys.stdout.write(strip_iac(data).decode("utf-8", "replace"))
        sys.stdout.flush()
    stop = True
    print("\n[disconnected]")


threading.Thread(target=receiver, daemon=True).start()
print(f"connected to {host}:{port} - Ctrl-C to quit")
try:
    while not stop:
        if msvcrt.kbhit():
            ch = msvcrt.getwch()
            if ch in ("\x00", "\xe0"):  # function / arrow key lead-in
                msvcrt.getwch()
                continue
            if ch == "\x03":  # Ctrl-C as a character
                break
            if ch == "\r":
                ch = "\n"
            sock.sendall(ch.encode("utf-8", "replace"))
        else:
            time.sleep(0.01)
except KeyboardInterrupt:
    pass
stop = True
try:
    sock.close()
except OSError:
    pass
