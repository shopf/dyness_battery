"""Lokales Dyness / Raymon Logger-TCP-Protokoll (Standardport 5005)."""
from __future__ import annotations

import struct
import uuid
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

MAX_FRAME = 1_048_576

OP_LOGIN = b"\x91\x00"
OP_TIME = b"\x91\x22"
OP_CONFIG = b"\x91\x71"
OP_UPLOAD = b"\x91\x04"
OP_COMMAND_RESULT = b"\x91\x87"
OP_GREETING = b"\x00\x7f"
OP_COMMAND = b"\x00\x77"
OP_ACK_CONFIG = b"\x99\x71"
OP_ACK_UPLOAD = b"\x99\x04"

ACK_FOR = {OP_CONFIG: OP_ACK_CONFIG, OP_UPLOAD: OP_ACK_UPLOAD}

MEASUREMENT_CONFIG = 3600
MEASUREMENT_BANK = 14002
MEASUREMENT_BOARD = 15002

BITMASK_FIELDS = (3200, 3300, 3400, 3500, 4000, 17600, 17700, 17800, 17900, 18000, 19700)

# Protokoll-Handshakes dürfen nicht übersetzt werden (erwartet der Dongle exakt so)
GREETING_TEXT = "This is dyness.raymon service. node id is '{}'"


class FrameError(ValueError):
    """Der Bytestrom lässt sich nicht in gültige Frames zerlegen; Verbindung wird getrennt."""


class FieldError(ValueError):
    """Typisierte Datenfelder eines Frames konnten nicht geparst werden."""


@dataclass
class Frame:
    raw: bytes
    serial: str
    opcode: bytes
    body: bytes

    @property
    def opcode_hex(self) -> str:
        return self.opcode.hex()


@dataclass
class TypedField:
    id: int
    type: str
    value: Any
    raw: bytes


@dataclass
class Upload:
    measurement_code: int
    name: str
    timestamp_ms: Optional[int]
    fields: List[TypedField] = field(default_factory=list)

    @property
    def is_bank(self) -> bool:
        return self.name.endswith("-BMS") or self.name.endswith("-BDU")

    def points(self) -> Dict[int, Any]:
        return {f.id: f.value for f in self.fields}


def parse_header(raw: bytes) -> Frame:
    """Parst Längenpräfix, Seriennummern-Header und Opcode eines vollständigen Frames."""
    if len(raw) < 7:
        raise FrameError(f"Frame zu kurz ({len(raw)} bytes)")
    serial_len = raw[4]
    end = 5 + serial_len
    if serial_len > 48 or end + 2 > len(raw):
        raise FrameError("Ungültiger Seriennummern-Header")
    return Frame(
        raw=raw,
        serial=raw[5:end].decode("ascii", "replace"),
        opcode=raw[end:end + 2],
        body=raw[end + 2:],
    )


class FrameBuffer:
    """Setzt längenpräfixierte Frames aus einem TCP-Bytestrom zusammen."""

    def __init__(self) -> None:
        self._buf = bytearray()

    def feed(self, data: bytes) -> List[Frame]:
        self._buf.extend(data)
        frames = []
        while len(self._buf) >= 4:
            n = int.from_bytes(self._buf[:4], "big")
            if n < 3 or n > MAX_FRAME:
                raise FrameError(f"Ungültige Frame-Länge {n}")
            if len(self._buf) < 4 + n:
                break
            raw = bytes(self._buf[:4 + n])
            del self._buf[:4 + n]
            frames.append(parse_header(raw))
        return frames


def read_fields(data: bytes, start: int, count: int) -> List[TypedField]:
    """Liest die typisierten Datenfelder (T, D, L, F, I, S, B) aus dem Payload."""
    fields = []
    pos = start
    for _ in range(count):
        if pos + 5 > len(data):
            raise FieldError("Abgeschnittener Feld-Header")
        fid = int.from_bytes(data[pos:pos + 4], "big")
        typ = chr(data[pos + 4])
        pos += 5
        if typ == "T":
            if pos >= len(data):
                raise FieldError("Fehlende Textlänge")
            n = data[pos]
            pos += 1
        elif typ in ("D", "L"):
            n = 8
        elif typ in ("F", "I"):
            n = 4
        elif typ == "S":
            n = 2
        elif typ == "B":
            n = 1
        else:
            raise FieldError(f"Unbekannter Feldtyp 0x{ord(typ):02X} für Feld {fid}")
        if pos + n > len(data):
            raise FieldError(f"Abgeschnittene Daten für Feld {fid}")
        raw = data[pos:pos + n]
        pos += n
        if typ == "T":
            value: Any = raw.rstrip(b"\x00").decode("utf-8", "replace")
        elif typ == "F":
            value = struct.unpack(">f", raw)[0]
        elif typ == "D":
            value = struct.unpack(">d", raw)[0]
        else:
            value = int.from_bytes(raw, "big")
        fields.append(TypedField(fid, typ, value, raw))
    if pos != len(data):
        raise FieldError(f"Felder endeten bei Byte {pos} von {len(data)}")
    return fields


def parse_upload(frame: Frame) -> Upload:
    """Parst den Body eines 9104- oder 9171-Frames (Code, Name, Metadaten, Felder)."""
    body = frame.body
    if len(body) < 5:
        raise FieldError("Abgeschnittener Messungscode")
    code = int.from_bytes(body[0:2], "big")
    name_len = body[4]
    name_end = 5 + name_len
    count_pos = name_end + 12
    if count_pos >= len(body):
        raise FieldError("Abgeschnittener Messungs-Header")
    name = body[5:name_end].decode("ascii", "replace")
    meta = body[name_end:count_pos]
    timestamp_ms = int.from_bytes(meta[1:9], "big") if meta[0] == 0x01 else None
    return Upload(code, name, timestamp_ms, read_fields(body, count_pos + 1, body[count_pos]))


def expand_bits(points: Dict[int, Any]) -> Dict[int, Any]:
    """Ergänzt Einzelbit-Punkte <id + n> für Bit n - 1 jedes Bitmasken-Feldes."""
    out = dict(points)
    for word in BITMASK_FIELDS:
        value = points.get(word)
        if not isinstance(value, int):
            continue
        for bit in range(8):
            out.setdefault(word + bit + 1, (value >> bit) & 1)
    return out


def build_frame(serial: str, opcode: bytes, body: bytes = b"") -> bytes:
    sn = serial.encode("ascii")
    payload = bytes([len(sn)]) + sn + opcode + body
    return len(payload).to_bytes(4, "big") + payload


def build_greeting(node_id: Optional[str] = None) -> bytes:
    text = GREETING_TEXT.format(node_id or str(uuid.uuid4()))
    return build_frame("", OP_GREETING, text.encode("ascii"))


def build_login_ok(serial: str) -> bytes:
    return build_frame(serial, OP_LOGIN, b"\x01")


def build_time_reply(serial: str, epoch_ms: int) -> bytes:
    return build_frame(serial, OP_TIME, epoch_ms.to_bytes(8, "big"))


def build_ack(serial: str, opcode: bytes) -> bytes:
    return build_frame(serial, ACK_FOR[opcode], b"\x01")


def endpoint_replies(frame: Frame, now_ms: int) -> List[bytes]:
    """Erzeugt die Server-Antwortpakete für einen eingehenden Logger-Frame."""
    if frame.opcode == OP_LOGIN:
        return [build_greeting(), build_login_ok(frame.serial)]
    if frame.opcode == OP_TIME:
        return [build_time_reply(frame.serial, now_ms)]
    if frame.opcode in ACK_FOR:
        return [build_ack(frame.serial, frame.opcode)]
    return []
