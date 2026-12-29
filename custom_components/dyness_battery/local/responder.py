"""Beantwortet DynessDataCoordinator._call aus lokalen Logger-Daten mit Cloud-Fallback."""
from __future__ import annotations

import datetime as dt
import logging
import time
from typing import Any, Awaitable, Callable, Dict, List, Optional

from .store import CREATE_TIME_TOLERANCE_S, LocalStore, Sample

_LOGGER = logging.getLogger(__name__)

PATH_STORAGE_LIST = "/v1/device/storage/list"
PATH_STORAGE_DETAIL = "/v1/device/household/storage/detail"
PATH_BIND = "/v1/device/bindSn"
PATH_STATION = "/v1/station/info"
PATH_REALTIME = "/v1/device/realTime/data"
PATH_POWER = "/v1/device/getLastPowerDataBySn"
PATH_RUNNING = "/v1/device/getLastRunningDataBySn"

CloudCall = Callable[..., Awaitable[Dict[str, Any]]]


def ok(data: Any) -> Dict[str, Any]:
    return {"code": 200, "data": data, "info": "local"}


def format_value(value: Any) -> str:
    if isinstance(value, bool):
        return str(int(value))
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        return str(float(f"{value:.7g}"))
    return "" if value is None else str(value)


def format_time(epoch_s: float) -> str:
    return dt.datetime.fromtimestamp(epoch_s, dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def sample_time(sample: Sample) -> float:
    if sample.timestamp_ms is not None:
        metadata = sample.timestamp_ms / 1000
        if abs(metadata - sample.received) <= CREATE_TIME_TOLERANCE_S:
            return metadata
    return sample.received


def point_items(points: Dict[int, Any]) -> List[Dict[str, Any]]:
    return [
        {"flag": False, "pointId": str(pid), "pointValue": format_value(value)}
        for pid, value in points.items()
    ]


def realtime_items(store: LocalStore, sn: Optional[str]) -> Optional[List[Dict[str, Any]]]:
    if sn is not None and sn in store.boards:
        sample = store.boards[sn]
        return [{"flag": False, "pointId": "T", "pointValue": format_time(sample_time(sample))}] + point_items(sample.points)
    if store.bank is None:
        return None
    boards = store.board_serials()
    return [
        {"flag": False, "pointId": "T", "pointValue": format_time(sample_time(store.bank))},
        {"flag": False, "pointId": "SUB", "pointValue": ",".join(boards)},
        {"flag": False, "pointId": "TIME", "pointValue": ",".join(
            format_time(sample_time(store.boards[b])) for b in boards
        )},
    ] + point_items(store.bank.points)


def power_data(store: LocalStore) -> Optional[Dict[str, Any]]:
    if store.bank is None:
        return None
    points = store.bank.points
    created = store.create_time()
    out: Dict[str, Any] = {"createTime": format_time(created["time"]) if created else None}
    if 800 in points:
        out["soc"] = format_value(points[800])
    voltage, current = points.get(600), points.get(700)
    if isinstance(current, (int, float)):
        out["realTimeCurrent"] = format_value(current)
        if isinstance(voltage, (int, float)):
            out["realTimePower"] = format_value(round(voltage * current, 1))
    return out


class LocalFirstResponder:
    """Kapselt coordinator._call: liefert frische lokale Logger-Daten zurück
    und fällt ansonsten nahtlos auf die reguläre Dyness Cloud-API zurück.
    """

    def __init__(
        self,
        store: Any,
        *,
        cloud_call: CloudCall,
        bank_sn: Callable[[], Optional[str]],
        clock: Callable[[], float] = time.time,
    ) -> None:
        self._root_store = store
        self.cloud_call = cloud_call
        self._bank_sn = bank_sn
        self.clock = clock
        self._using_local: bool = False

    def _get_store(self) -> Optional[LocalStore]:
        if hasattr(self._root_store, "get_for_bank"):
            return self._root_store.get_for_bank(self._bank_sn())
        return self._root_store

    async def __call__(
        self, session: Any, path: str, body_dict: Dict[str, Any], *args: Any, **kwargs: Any
    ) -> Dict[str, Any]:
        now = self.clock()
        store = self._get_store()
        local_fresh = store is not None and store.is_fresh(now)

        if local_fresh != self._using_local:
            self._using_local = local_fresh
            target = self._bank_sn() or "unbekannt"
            if local_fresh:
                _LOGGER.info("Dyness Lokal (Beta) [%s]: Frische lokale Daten aktiv – nutze lokalen Speicher", target)
            else:
                _LOGGER.info("Dyness Lokal (Beta) [%s]: Keine frischen lokalen Daten – Fallback auf Cloud-API", target)

        if local_fresh and store is not None:
            sn = (body_dict or {}).get("deviceSn")
            if path == PATH_REALTIME:
                if sn and sn in store.boards and store.board_is_fresh(sn, now):
                    items = realtime_items(store, sn)
                    if items is not None:
                        return ok(items)
                elif sn == self._bank_sn() or (sn and sn == store.bank_sn):
                    items = realtime_items(store, sn)
                    if items is not None:
                        return ok(items)

            elif path == PATH_POWER:
                pdata = power_data(store)
                if pdata is not None:
                    return ok(pdata)

            elif path == PATH_STORAGE_LIST:
                resp = await self.cloud_call(session, path, body_dict, *args, **kwargs)
                items = (resp.get("data") or {}).get("list")
                if isinstance(items, list):
                    for item in items:
                        dev_sn = item.get("deviceSn")
                        dev_store = (
                            self._root_store.get_for_bank(dev_sn)
                            if hasattr(self._root_store, "get_for_bank")
                            else store
                        )
                        if dev_store is not None and dev_store.is_fresh(now):
                            item["deviceCommunicationStatus"] = "Local"
                            if dev_store.last_upload is not None:
                                item["dataUpdateTime"] = dt.datetime.fromtimestamp(
                                    dev_store.last_upload, dt.timezone.utc
                                ).strftime("%Y-%m-%d %H:%M:%S UTC+00:00")
                return resp

            elif path == PATH_STORAGE_DETAIL:
                resp = await self.cloud_call(session, path, body_dict, *args, **kwargs)
                data = resp.get("data")
                if isinstance(data, dict):
                    data["deviceCommunicationStatus"] = "Local"
                    if store.last_upload is not None:
                        data["dataUpdateTime"] = dt.datetime.fromtimestamp(
                            store.last_upload, dt.timezone.utc
                        ).strftime("%Y-%m-%d %H:%M:%S UTC+00:00")
                return resp

        # Standardweg: Online-API (auch für statische Infos, v2-Calls & Schreibbefehle)
        resp = await self.cloud_call(session, path, body_dict, *args, **kwargs)
        # Solange im Lokal-Modus noch kein frisches Paket vorliegt (z. B. direkt nach HA-Neustart),
        # nur wirklich veraltete Cloud-Zeitstempel (> 3 Intervalle) unterdrücken.
        # Ist keine DNS-Umleitung aktiv und die Cloud liefert frische Daten, bleiben die Zeitstempel erhalten.
        max_age_s = 3 * (store.interval_s if store is not None else 300)

        def _is_stale_ts(raw: Any) -> bool:
            if not isinstance(raw, str) or not raw.strip():
                return False
            cleaned = raw.strip().replace(" UTC+00:00", "").replace("Z", "")
            for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"):
                try:
                    parsed = dt.datetime.strptime(cleaned, fmt).replace(tzinfo=dt.timezone.utc)
                    return (now - parsed.timestamp()) > max_age_s
                except ValueError:
                    continue
            return False

        if isinstance(resp, dict):
            if path == PATH_STORAGE_LIST:
                items = (resp.get("data") or {}).get("list")
                if isinstance(items, list):
                    for item in items:
                        if isinstance(item, dict) and _is_stale_ts(item.get("dataUpdateTime")):
                            item.pop("dataUpdateTime", None)
            elif path == PATH_STORAGE_DETAIL:
                data = resp.get("data")
                if isinstance(data, dict) and _is_stale_ts(data.get("dataUpdateTime")):
                    data.pop("dataUpdateTime", None)
            elif path == PATH_POWER:
                data = resp.get("data")
                if isinstance(data, dict) and _is_stale_ts(data.get("createTime")):
                    data.pop("createTime", None)
                elif isinstance(data, list):
                    for item in data:
                        if isinstance(item, dict) and _is_stale_ts(item.get("createTime")):
                            item.pop("createTime", None)
            elif path == PATH_REALTIME:
                data = resp.get("data")
                if isinstance(data, list):
                    resp["data"] = [
                        pt for pt in data
                        if not (
                            isinstance(pt, dict)
                            and pt.get("pointId") == "T"
                            and _is_stale_ts(pt.get("pointValue"))
                        )
                    ]
        return resp
