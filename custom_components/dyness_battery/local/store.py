"""Zwischenspeicher für lokale Logger-Daten: Bank, Module und Logger-Diagnose."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from .protocol import MEASUREMENT_CONFIG, Upload, expand_bits

DEFAULT_INTERVAL_S = 300
CREATE_TIME_TOLERANCE_S = 300
LOGGER_DIAGNOSTIC_FIELDS = (601000, 602000, 613200, 850000, 851000)


@dataclass
class Sample:
    name: str
    points: Dict[int, Any]
    timestamp_ms: Optional[int]
    received: float


@dataclass
class Cycle:
    started: float
    boards: List[str] = field(default_factory=list)
    duplicates: List[str] = field(default_factory=list)
    complete: bool = False


class LocalStore:
    """Hält die neuesten Messwerte pro Bank und Modul und verfolgt Upload-Zyklen."""

    def __init__(self) -> None:
        self.logger_serial: Optional[str] = None
        self.logger_points: Dict[int, Any] = {}
        self.bank: Optional[Sample] = None
        self.boards: Dict[str, Sample] = {}
        self.cycle: Optional[Cycle] = None
        self.last_upload: Optional[float] = None
        self.cycles_completed = 0

    @property
    def bank_sn(self) -> Optional[str]:
        return self.bank.name if self.bank else None

    @property
    def interval_s(self) -> int:
        value = self.logger_points.get(850000)
        return value if isinstance(value, int) and value > 0 else DEFAULT_INTERVAL_S

    @property
    def timeout_s(self) -> int:
        return 2 * self.interval_s

    @property
    def expected_boards(self) -> Optional[int]:
        for value in ((self.bank.points.get(400) if self.bank else None), self.logger_points.get(851000)):
            if isinstance(value, int) and value > 0:
                return value
        return None

    def is_fresh(self, now: float) -> bool:
        return self.last_upload is not None and now - self.last_upload <= self.timeout_s

    def board_is_fresh(self, sn: str, now: float) -> bool:
        sample = self.boards.get(sn)
        return sample is not None and now - sample.received <= self.timeout_s

    def ingest(self, serial: str, upload: Upload, received: float) -> List[Dict[str, Any]]:
        """Speichert einen geparsten Upload-Frame."""
        self.logger_serial = serial or self.logger_serial
        points = expand_bits(upload.points())
        sample = Sample(upload.name, points, upload.timestamp_ms, received)

        if upload.measurement_code == MEASUREMENT_CONFIG and not upload.is_bank:
            self.logger_points.update(
                {k: v for k, v in points.items() if k in LOGGER_DIAGNOSTIC_FIELDS}
            )
            return []

        events: List[Dict[str, Any]] = []
        self.last_upload = received
        if upload.is_bank:
            events.extend(self.finish_cycle())
            self.bank = sample
            self.cycle = Cycle(started=received)
            return events

        key = str(points.get(10000) or upload.name)
        self.boards[key] = sample
        if self.cycle is None:
            self.cycle = Cycle(started=received)
        if key in self.cycle.boards:
            self.cycle.duplicates.append(key)
        else:
            self.cycle.boards.append(key)
        expected = self.expected_boards
        if not self.cycle.complete and expected and len(self.cycle.boards) >= expected:
            self.cycle.complete = True
            self.cycles_completed += 1
            events.append({"event": "cycle_complete"})
        return events

    def finish_cycle(self) -> List[Dict[str, Any]]:
        cycle = self.cycle
        if cycle is None or cycle.complete or self.bank is None:
            return []
        cycle.complete = True
        self.cycles_completed += 1
        return [{"event": "cycle_complete"}]

    def create_time(self) -> Optional[Dict[str, Any]]:
        if self.bank is None:
            return None
        received = self.bank.received
        if self.bank.timestamp_ms is None:
            return {"time": received, "source": "received", "offset_s": None}
        offset = self.bank.timestamp_ms / 1000 - received
        if abs(offset) > CREATE_TIME_TOLERANCE_S:
            return {"time": received, "source": "received", "offset_s": round(offset, 1)}
        return {"time": self.bank.timestamp_ms / 1000, "source": "metadata", "offset_s": round(offset, 1)}

    def board_serials(self) -> List[str]:
        return list(self.boards)


class MultiLocalStore:
    """Verwaltet separate LocalStore-Instanzen für mehrere Batterien über einen Port."""

    def __init__(self) -> None:
        self._by_logger: Dict[str, LocalStore] = {}
        self._by_bank: Dict[str, LocalStore] = {}

    def get_for_bank(self, bank_sn: Optional[str]) -> Optional[LocalStore]:
        if not bank_sn:
            return next(iter(self._by_bank.values()), None)
        if bank_sn in self._by_bank:
            return self._by_bank[bank_sn]
        prefix = bank_sn[:-4] if bank_sn.endswith(("-BMS", "-BDU")) else bank_sn
        if prefix in self._by_logger:
            return self._by_logger[prefix]
        for bsn, store in self._by_bank.items():
            if bsn.startswith(prefix) or prefix.startswith(bsn):
                return store
        return None

    def ingest(self, serial: str, upload: Upload, received: float) -> List[Dict[str, Any]]:
        key = serial or (
            upload.name[:-4] if upload.name.endswith(("-BMS", "-BDU")) else upload.name
        )
        store = self._by_logger.get(key)
        if store is None:
            store = LocalStore()
            if key:
                self._by_logger[key] = store
        events = store.ingest(serial, upload, received)
        if store.bank_sn:
            self._by_bank[store.bank_sn] = store
        return events

    def finish_cycle(self) -> List[Dict[str, Any]]:
        events: List[Dict[str, Any]] = []
        for store in set(list(self._by_logger.values()) + list(self._by_bank.values())):
            events.extend(store.finish_cycle())
        return events

    @property
    def timeout_s(self) -> int:
        stores = list(self._by_bank.values()) or list(self._by_logger.values())
        return max((s.timeout_s for s in stores), default=2 * DEFAULT_INTERVAL_S)
