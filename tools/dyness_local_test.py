#!/usr/bin/env python3
"""
Dyness Local (Beta) Diagnose- & Netzwerk-Testskript (Port 5005).

Nutzt exakt das echte Dyness/Raymon-TCP-Frame-Format (4-Byte Big-Endian-Länge,
Seriennummern-Header, 2-Byte-Opcode 0x9100 / 0x9122 / 0x9171 / 0x9104).

Ohne Argumente startet automatisch die Komplett-Diagnose (max. ~60 Sekunden):
  1. DNS-Umleitungs-Check (dyness.com & raymoniot.com)
  2. Erreichbarkeit & echter Raymon-Handshake gegen Home Assistant (Port 5005)
  3. Kurzer Sniffer-Check (falls HA noch nicht aktiv ist)
"""
from __future__ import annotations

import argparse
import datetime as dt
import socket
import sys
import time
import uuid

OP_LOGIN = b"\x91\x00"
OP_TIME = b"\x91\x22"
OP_CONFIG = b"\x91\x71"
OP_UPLOAD = b"\x91\x04"
OP_GREETING = b"\x00\x7f"
OP_ACK_CONFIG = b"\x99\x71"
OP_ACK_UPLOAD = b"\x99\x04"

ACK_FOR = {OP_CONFIG: OP_ACK_CONFIG, OP_UPLOAD: OP_ACK_UPLOAD}
GREETING_TEXT = "This is dyness.raymon service. node id is '{}'"

LOGGER_DOMAINS = [
    "logger." + "dyness.com",
    "cloud." + "raymoniot.com",
]

def build_frame(serial: str, opcode: bytes, body: bytes = b"") -> bytes:
    """Baut einen Frame exakt wie custom_components/dyness_battery/local/protocol.py."""
    sn = serial.encode("ascii")
    payload = bytes([len(sn)]) + sn + opcode + body
    return len(payload).to_bytes(4, "big") + payload

def parse_frame(raw: bytes) -> tuple[str, bytes, bytes]:
    serial_len = raw[4]
    end = 5 + serial_len
    serial = raw[5:end].decode("ascii", "replace")
    opcode = raw[end : end + 2]
    body = raw[end + 2 :]
    return serial, opcode, body

def mask_sn(sn: str) -> str:
    cleaned = sn.strip()
    if len(cleaned) <= 6:
        return "***"
    return f"{cleaned[:4]}***{cleaned[-3:]}"

def _is_private_ip(ip: str) -> bool:
    if ":" in ip:
        low = ip.lower()
        return low == "::1" or low.startswith(("fc", "fd", "fe80"))
    parts = ip.split(".")
    if len(parts) != 4:
        return False
    try:
        a, b = int(parts[0]), int(parts[1])
    except ValueError:
        return False
    return a in (10, 127) or (a == 172 and 16 <= b <= 31) or (a == 192 and b == 168)

def run_dns_check() -> dict[str, dict]:
    print("\n=== 1. DNS-Umleitungs-Check ===")
    results: dict[str, dict] = {}
    for domain in LOGGER_DOMAINS:
        try:
            infos = socket.getaddrinfo(domain, 5005, proto=socket.IPPROTO_TCP)
            ips = sorted({info[4][0] for info in infos})
            local_ips = [ip for ip in ips if _is_private_ip(ip)]
            is_local = bool(local_ips)
            status = "LOKAL UMGELEITET (OK)" if is_local else "ÖFFENTLICHE CLOUD-IP (nicht umgeleitet)"
            print(f"  {domain:<24} -> {', '.join(ips):<20} [{status}]")
            results[domain] = {"ok": is_local, "ips": ips, "local_ips": local_ips, "error": None}
        except socket.gaierror as err:
            print(f"  {domain:<24} -> DNS-Fehler: {err}")
            results[domain] = {"ok": False, "ips": [], "local_ips": [], "error": str(err)}
    return results

def run_ping(host: str, port: int, handshake: bool, timeout: float = 5.0) -> tuple[int, str]:
    print(f"\n=== 2. TCP- & Handshake-Test zu {host}:{port} ===")
    try:
        with socket.create_connection((host, port), timeout=timeout) as sock:
            sock.settimeout(timeout)
            local_addr = sock.getsockname()
            print(f"  [OK] TCP-Verbindung hergestellt (von {local_addr[0]}:{local_addr[1]})")

            if not handshake:
                return 0, f"TCP erreichbar ({host}:{port})"

            # Echten Raymon/Dyness OP_LOGIN (0x9100) senden
            frame = build_frame("TESTLOGGER000001", OP_LOGIN, b"\x00")
            sock.sendall(frame)
            print("  [->] OP_LOGIN (0x9100) gesendet, warte auf Greeting & Login-OK...")

            resp = sock.recv(1024)
            if not resp:
                msg = "Verbindung vom Listener blockiert (Quell-IP außerhalb erlaubter Subnetze)"
                print(f"  [BLOCKIERT] {msg}")
                return 2, msg

            if b"dyness.raymon service" in resp:
                msg = f"Raymon-Handshake erfolgreich ({len(resp)} Bytes Greeting + Login-OK von {host}:{port})"
                print(f"  [OK] {msg}")
                return 0, msg

            msg = f"Antwort erhalten ({len(resp)} Bytes: {resp[:32].hex()})"
            print(f"  [OK] {msg}")
            return 0, msg

    except TimeoutError:
        msg = f"Timeout nach {timeout}s (Firewall/Router blockiert Port {port} oder HA nicht erreichbar)"
        print(f"  [FEHLER] {msg}")
        return 1, msg
    except ConnectionRefusedError:
        msg = f"Verbindung abgelehnt auf {host}:{port} (Lokal-Modus in HA deaktiviert oder falscher Port)"
        print(f"  [FEHLER] {msg}")
        return 1, msg
    except OSError as err:
        msg = f"Netzwerkfehler: {err}"
        print(f"  [FEHLER] {msg}")
        return 1, msg

def run_listener(bind_host: str, port: int, duration: int = 0) -> dict:
    print(f"\n=== 3. Lokal-Sniffer auf {bind_host}:{port} ===")
    if duration > 0:
        print(f"Lauscht max. {duration} Sekunden auf Pakete vom Dyness-Logger (Abbruch mit Strg+C)...")
    else:
        print("Lauscht dauerhaft auf Pakete vom Dyness-Logger (Beenden mit Strg+C)...")

    stats = {"started": False, "peers": set(), "logins": 0, "uploads": 0, "times": 0, "error": None}
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.settimeout(1.0)
    try:
        srv.bind((bind_host, port))
        srv.listen(5)
        stats["started"] = True
    except OSError as err:
        stats["error"] = str(err)
        print(f"  [INFO] Port {port} konnte nicht gebunden werden ({err}) – läuft vermutlich bereits in HA.")
        return stats

    deadline = (time.monotonic() + duration) if duration > 0 else None

    try:
        while True:
            if deadline is not None and time.monotonic() >= deadline:
                print(f"  Zeitfenster ({duration}s) beendet.")
                break
            try:
                conn, addr = srv.accept()
            except TimeoutError:
                continue

            now = dt.datetime.now().strftime("%H:%M:%S")
            stats["peers"].add(addr[0])
            print(f"  [{now}] Logger verbunden von {addr[0]}:{addr[1]}")
            conn.settimeout(15.0)
            buf = bytearray()
            try:
                while True:
                    if deadline is not None and time.monotonic() >= deadline:
                        break
                    try:
                        chunk = conn.recv(4096)
                    except TimeoutError:
                        break
                    if not chunk:
                        break
                    buf.extend(chunk)
                    while len(buf) >= 4:
                        n = int.from_bytes(buf[:4], "big")
                        if n < 3 or n > 1_048_576:
                            print(f"    [WARN] Ungültige Frame-Länge {n}, trenne Verbindung")
                            buf.clear()
                            break
                        if len(buf) < 4 + n:
                            break
                        raw = bytes(buf[: 4 + n])
                        del buf[: 4 + n]

                        serial, opcode, body = parse_frame(raw)
                        ts = dt.datetime.now().strftime("%H:%M:%S")
                        sn_masked = mask_sn(serial)

                        if opcode == OP_LOGIN:
                            stats["logins"] += 1
                            print(f"    [{ts}] OP_LOGIN  (0x9100) sn={sn_masked}")
                            greeting = build_frame("", OP_GREETING, GREETING_TEXT.format(uuid.uuid4()).encode("ascii"))
                            login_ok = build_frame(serial, OP_LOGIN, b"\x01")
                            conn.sendall(greeting + login_ok)
                        elif opcode == OP_TIME:
                            stats["times"] += 1
                            epoch_ms = int(time.time() * 1000)
                            print(f"    [{ts}] OP_TIME   (0x9122) sn={sn_masked} -> sende Zeit")
                            conn.sendall(build_frame(serial, OP_TIME, epoch_ms.to_bytes(8, "big")))
                        elif opcode in (OP_UPLOAD, OP_CONFIG):
                            stats["uploads"] += 1
                            op_name = "OP_UPLOAD" if opcode == OP_UPLOAD else "OP_CONFIG"
                            print(f"    [{ts}] {op_name} (0x{opcode.hex()}) sn={sn_masked} body={len(body)}B")
                            conn.sendall(build_frame(serial, ACK_FOR[opcode], b"\x01"))
                        else:
                            print(f"    [{ts}] OP_0x{opcode.hex()} sn={sn_masked} body={len(body)}B")
            finally:
                conn.close()
    except KeyboardInterrupt:
        print("\n  Sniffer durch Benutzer beendet.")
    finally:
        srv.close()
    return stats

def run_auto_suite(ha_ip: str | None, port: int, sniff_seconds: int) -> int:
    start_ts = time.monotonic()
    print("============================================================")
    print("  Dyness Local (Beta) – Automatische Komplett-Diagnose")
    print("============================================================")

    dns_res = run_dns_check()
    detected_ips: list[str] = []
    for info in dns_res.values():
        for ip in info.get("local_ips", []):
            if ip not in detected_ips:
                detected_ips.append(ip)

    target_ip = ha_ip or (detected_ips[0] if detected_ips else None)

    ping_rc = None
    ping_msg = "Keine lokale Ziel-IP erkannt (weder per DNS-Umleitung noch per --ha-ip)"
    if target_ip:
        ping_rc, ping_msg = run_ping(target_ip, port, handshake=True)

    elapsed = time.monotonic() - start_ts
    remaining = max(0, int(sniff_seconds - elapsed))
    sniff_stats = None
    if ping_rc != 0 and remaining >= 10:
        sniff_stats = run_listener("0.0.0.0", port, duration=remaining)

    total_s = round(time.monotonic() - start_ts, 1)
    print("\n============================================================")
    print(f"  ZUSAMMENFASSUNG (Dauer: {total_s}s)")
    print("============================================================")
    for domain, info in dns_res.items():
        icon = "✅" if info["ok"] else "❌"
        detail = ", ".join(info["ips"]) if info["ips"] else (info["error"] or "keine Antwort")
        print(f"  {icon} DNS {domain:<22}: {detail}")

    if ping_rc == 0:
        print(f"  ✅ Port {port} & Handshake       : {ping_msg}")
    elif ping_rc == 2:
        print(f"  ⚠️  Port {port} Subnetz-Filter   : {ping_msg}")
    else:
        print(f"  ❌ Port {port} Verbindung       : {ping_msg}")

    if sniff_stats is not None:
        if sniff_stats["started"]:
            print(
                f"  📡 Lokaler Sniffer ({remaining}s)   : "
                f"{len(sniff_stats['peers'])} Logger, "
                f"{sniff_stats['logins']}x Login, "
                f"{sniff_stats['uploads']}x Upload, "
                f"{sniff_stats['times']}x TimeSync"
            )
        else:
            print(f"  ℹ️  Lokaler Sniffer          : Übersprungen ({sniff_stats['error']})")

    print("============================================================")
    if all(d["ok"] for d in dns_res.values()) and ping_rc == 0:
        print("  🎉 Ergebnis: DNS-Umleitung & HA-Listener auf Port 5005 sind bereit!")
        return 0
    print("  👉 Hinweis: Prüfe die mit ❌/⚠️ markierten Punkte oben.")
    return 1

def main() -> int:
    parser = argparse.ArgumentParser(description="Dyness Local (Beta) Diagnose-Tool")
    parser.add_argument("--ha-ip", metavar="IP", help="Optionale IP von Home Assistant (wird sonst aus DNS erkannt)")
    parser.add_argument("--ping", metavar="HA_IP", help="Nur TCP-/Handshake-Test gegen HA auf Port 5005 ausführen")
    parser.add_argument("--handshake", action="store_true", help="Sendet beim --ping zusätzlich einen Test-LOGIN-Frame")
    parser.add_argument("--listen", action="store_true", help="Nur lokalen Test-Listener auf Port 5005 starten")
    parser.add_argument("--bind", default="0.0.0.0", help="Bind-Adresse für --listen (Standard: 0.0.0.0)")
    parser.add_argument("--port", type=int, default=5005, help="TCP-Port (Standard: 5005)")
    parser.add_argument("--duration", type=int, default=50, help="Max. Laufzeit in Sekunden (Standard: 50s im Auto-Modus, 0 = unbegrenzt bei --listen)")
    parser.add_argument("--dns-check", action="store_true", help="Nur DNS-Auflösung der Dyness-Logger-Domains prüfen")
    args = parser.parse_args()

    if args.dns_check or args.ping or args.listen:
        if args.dns_check:
            run_dns_check()
        if args.ping:
            rc, _ = run_ping(args.ping, args.port, args.handshake)
            return rc
        if args.listen:
            listen_dur = 0 if "--duration" not in sys.argv else args.duration
            run_listener(args.bind, args.port, listen_dur)
            return 0
        return 0

    return run_auto_suite(args.ha_ip, args.port, sniff_seconds=args.duration)

if __name__ == "__main__":
    sys.exit(main())
