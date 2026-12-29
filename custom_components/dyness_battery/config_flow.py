"""Config Flow für Dyness Battery Integration."""
import logging

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResult

from . import DOMAIN, _BMS_SUFFIXES, _is_success
import hashlib
import hmac
import base64
import aiohttp
from email.utils import formatdate

_LOGGER = logging.getLogger(__name__)

# API Domains je Region
API_REGIONS = {
    "europe": "https://open-api.dyness.com",
    "apac":   "https://apacopen-api.dyness.com",
}


def _build_headers_cf(api_id, api_secret, body, path):
    date = formatdate(timeval=None, localtime=False, usegmt=True)
    md5 = base64.b64encode(hashlib.md5(body.encode()).digest()).decode()
    sts = f"POST\n{md5}\napplication/json\n{date}\n{path}"
    sig = base64.b64encode(
        hmac.new(api_secret.encode(), sts.encode(), "sha1").digest()
    ).decode()
    return {
        "Content-Type": "application/json;charset=UTF-8",
        "Content-MD5": md5,
        "Date": date,
        "Authorization": f"API {api_id}:{sig}",
    }


async def _fetch_device_list(api_id: str, api_secret: str, api_base: str) -> list:
    """Gibt alle Geräte auf dem Account zurück (leere Liste bei jedem Fehler).

    Die Fehlerursache wird geloggt (WARNING), damit ein fehlgeschlagener
    Auto-Setup-Versuch aus dem HA-Log nachvollziehbar ist. Zugangsdaten werden
    nie geloggt.
    """
    path = "/v1/device/storage/list"
    url = f"{api_base}/openapi/ems-device{path}"
    body = "{}"
    headers = _build_headers_cf(api_id, api_secret, body, path)
    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(
                url, headers=headers, data=body,
                timeout=aiohttp.ClientTimeout(total=10)
            ) as resp:
                result = await resp.json(content_type=None)
                if isinstance(result, dict) and _is_success(result):
                    device_list = (result.get("data", {}) or {}).get("list", []) or []
                    if not device_list:
                        _LOGGER.warning(
                            "Dyness setup: %s returned success but an EMPTY device list "
                            "(HTTP %s) – device may only be available via the v2 API or "
                            "belongs to another region/account",
                            api_base, resp.status,
                        )
                    return device_list
                err_code = str(result.get("code") or "") if isinstance(result, dict) else "?"
                err_msg = (
                    str(result.get("msg") or result.get("message") or result.get("info") or "")
                    if isinstance(result, dict)
                    else str(result)[:200]
                )
                auth_hint = (
                    " — authentication failed, please verify App ID and App Secret"
                    if err_code in ("401", "403", "10001", "10002")
                    or "ACCESS_DENIED" in err_msg.upper()
                    else ""
                )
                _LOGGER.warning(
                    "Dyness setup: device list request to %s failed (HTTP %s, code=%s, msg=%s)%s",
                    api_base, resp.status,
                    err_code,
                    err_msg or None,
                    auth_hint,
                )
    except Exception as err:  # noqa: BLE001
        _LOGGER.warning(
            "Dyness setup: device list request to %s raised %s: %s",
            api_base, type(err).__name__, err,
        )
    return []


def _select_bms_devices(device_list: list) -> list:
    """Wählt die einrichtbaren Geräte aus der Account-Liste (storage/list).

    - Mit BMS/BDU-Suffix: ein Eintrag pro physischem Gerät (wie bisher).
    - Ohne ein einziges Suffix-Gerät: alle Geräte (wie bisher).
    - Zusätzlich bleiben eigenständige Geräte OHNE Suffix erhalten (z.B. Tower Pro TP19
      oder Stack100 mit numerischer SN neben einem Tower T17 mit -BDU).
      Dafür muss ein Gerät eindeutig NICHT zu einem BMS/BDU-Eintrag gehören:
      eigene, nicht leere collectorSn, die kein BMS/BDU-Gerät nutzt, und eine SN,
      die nicht die Basis-SN eines BMS/BDU-Eintrags ist.
    Die Reihenfolge der API-Liste bleibt erhalten.
    """
    def _sn(d) -> str:
        return str(d.get("deviceSn") or "")

    bms_devices = [d for d in device_list if _sn(d).endswith(_BMS_SUFFIXES)]
    if not bms_devices:
        return device_list

    bms_base_sns = {
        _sn(d)[:-len(suffix)]
        for d in bms_devices
        for suffix in _BMS_SUFFIXES
        if _sn(d).endswith(suffix)
    }
    bms_dongles = {str(d["collectorSn"]) for d in bms_devices if d.get("collectorSn")}

    def _is_standalone(d) -> bool:
        sn, dongle = _sn(d), str(d.get("collectorSn") or "")
        return bool(sn) and sn not in bms_base_sns and bool(dongle) and dongle not in bms_dongles

    return [d for d in device_list if _sn(d).endswith(_BMS_SUFFIXES) or _is_standalone(d)]


# ── Options: Alarm-Delay ─────────────────────────────────────────────────────
# Konfigurierbare Mindestdauer bevor ein Alarm als Notification gemeldet wird.
# Verhindert Benachrichtigungen bei kurzzeitigen Transient-Ereignissen
# (z.B. Pack-High-Voltage beim Balancing auf 100% SOC).
ALARM_DELAY_OPTIONS = {
    "0":   "Sofort (Standard)",
    "15":  "15 Minuten",
    "30":  "30 Minuten",
    "60":  "60 Minuten",
    "120": "2 Stunden",
}

SCAN_INTERVAL_OPTIONS = {
    "0":  "Auto (5 / 10 / 15 Min.)",
    "2":  "2 Minuten",
    "3":  "3 Minuten",
    "5":  "5 Minuten",
    "10": "10 Minuten",
    "15": "15 Minuten",
    "30": "30 Minuten",
}


class DynessOptionsFlow(config_entries.OptionsFlow):
    """Options-Dialog: Alarm-Delay, Scan-Intervall & Lokaler Modus (Beta) konfigurieren."""

    async def async_step_init(self, user_input=None):
        if user_input is not None:
            cap_raw = str(user_input.get("battery_capacity_override", "")).strip()
            if cap_raw:
                try:
                    cap_val = float(cap_raw.replace(",", "."))
                    if cap_val <= 0:
                        raise ValueError
                except ValueError:
                    return self.async_show_form(
                        step_id="init",
                        data_schema=self._build_schema(user_input),
                        errors={"battery_capacity_override": "invalid_capacity"},
                    )
            port_val = user_input.get("local_port", 5005)
            try:
                port_int = int(port_val)
                if not (1024 <= port_int <= 65535):
                    raise ValueError
                user_input["local_port"] = port_int
            except (TypeError, ValueError):
                return self.async_show_form(
                    step_id="init",
                    data_schema=self._build_schema(user_input),
                    errors={"local_port": "invalid_port"},
                )

            # Integration neu laden, damit neue Optionen sofort wirksam werden
            self.hass.async_create_task(
                self.hass.config_entries.async_reload(self.config_entry.entry_id)
            )
            return self.async_create_entry(title="", data=user_input)

        return self.async_show_form(
            step_id="init",
            data_schema=self._build_schema(),
        )

    def _build_schema(self, prefill=None):
        prefill = prefill or {}
        current_interval = str(
            prefill.get("scan_interval_minutes")
            or self.config_entry.options.get("scan_interval_minutes", "0")
        )
        current_delay = str(
            prefill.get("alarm_delay_minutes")
            or self.config_entry.options.get("alarm_delay_minutes", "0")
        )
        current_cap = str(
            prefill.get("battery_capacity_override", "")
            or self.config_entry.options.get("battery_capacity_override", "")
        )
        current_local_enabled = bool(
            prefill.get("local_enabled")
            if "local_enabled" in prefill
            else self.config_entry.options.get("local_enabled", False)
        )
        current_local_port = int(
            prefill.get("local_port")
            or self.config_entry.options.get("local_port", 5005)
        )
        return vol.Schema({
            vol.Required(
                "scan_interval_minutes",
                default=current_interval,
            ): vol.In(SCAN_INTERVAL_OPTIONS),
            vol.Required(
                "alarm_delay_minutes",
                default=current_delay,
            ): vol.In(ALARM_DELAY_OPTIONS),
            # suggested_value zeigt aktuellen Wert an, erzwingt ihn aber nicht —
            # damit kann der User das Feld leeren (leerer String = kein Override)
            vol.Optional(
                "battery_capacity_override",
                description={"suggested_value": current_cap},
            ): str,
            vol.Optional(
                "local_enabled",
                default=current_local_enabled,
            ): bool,
            vol.Optional(
                "local_port",
                default=current_local_port,
            ): int,
        })


STEP_USER_DATA_SCHEMA = vol.Schema({
    vol.Required("api_id"): str,
    vol.Required("api_secret"): str,
    vol.Required("region", default="europe"): vol.In(["europe", "apac"]),
})


class DynessConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Config Flow für Dyness Battery."""

    VERSION = 1

    @staticmethod
    def async_get_options_flow(config_entry):
        """Options-Dialog für bestehende Einträge (Zahnrad-Button auf der Integrationskachel).
        
        Hinweis: config_entry wird NICHT an den Konstruktor übergeben — HA 2024.x setzt
        self.config_entry automatisch. Übergabe als Argument würde einen 500-Fehler auslösen.
        """
        return DynessOptionsFlow()

    def __init__(self):
        self._api_id = None
        self._api_secret = None
        self._api_base = None
        self._devices = []      # alle gefundenen Geräte
        self._region = "europe"
        self._discovery_failed = False

    async def async_step_user(self, user_input=None) -> FlowResult:
        """Schritt 1: API-Zugangsdaten + Region."""
        errors = {}

        if user_input is not None:
            self._api_id     = user_input["api_id"]
            self._api_secret = user_input["api_secret"]
            self._region     = user_input["region"]
            self._api_base   = API_REGIONS[self._region]

            device_list = await _fetch_device_list(
                self._api_id, self._api_secret, self._api_base
            )
            self._devices = _select_bms_devices(device_list)

            if not self._devices:
                # Auto-Erkennung fehlgeschlagen → direkt zum manuellen Einrichtungs-
                # schritt (Zugangsdaten + Region sind dort vorbelegt).
                _LOGGER.info(
                    "Dyness setup: automatic discovery found no devices – "
                    "switching to manual setup"
                )
                self._discovery_failed = True
                return await self.async_step_manual()
            elif len(self._devices) == 1:
                # Nur ein Gerät → direkt anlegen
                return await self._create_entry_for_device(self._devices[0])
            else:
                # Mehrere Geräte → Auswahl anbieten
                return await self.async_step_select_device()

        return self.async_show_form(
            step_id="user",
            data_schema=STEP_USER_DATA_SCHEMA,
            errors=errors,
        )

    async def async_step_select_device(self, user_input=None) -> FlowResult:
        """Schritt 2: Gerät auswählen (bei mehreren Geräten auf dem Account)."""
        errors = {}

        if user_input is not None:
            sn = user_input["device_sn"]
            device = next(
                (d for d in self._devices if d.get("deviceSn") == sn), None
            )
            if device:
                return await self._create_entry_for_device(device)
            errors["base"] = "device_not_found"

        # Auswahl-Liste aufbauen
        device_options = {
            d["deviceSn"]: (
                f"{d.get('deviceModelName', 'Dyness')} — "
                f"{d.get('stationName', d['deviceSn'])} "
                f"({d.get('workStatus', '?')})"
            )
            for d in self._devices
            if d.get("deviceSn")
        }

        schema = vol.Schema({
            vol.Required("device_sn"): vol.In(device_options),
        })

        return self.async_show_form(
            step_id="select_device",
            data_schema=schema,
            errors=errors,
            description_placeholders={
                "count": str(len(self._devices)),
            },
        )

    async def _create_entry_for_device(self, device: dict) -> FlowResult:
        """Legt einen Config Entry für ein Gerät an."""
        sn = device.get("deviceSn", "")
        station_name = device.get("stationName") or "Dyness Battery"

        # unique_id = api_id + deviceSN → jedes Gerät separat konfigurierbar
        await self.async_set_unique_id(f"{self._api_id}_{sn}")
        self._abort_if_unique_id_configured()

        return self.async_create_entry(
            title=station_name,
            data={
                "api_id":     self._api_id,
                "api_secret": self._api_secret,
                "api_base":   self._api_base,
                "device_sn":  sn,
                "dongle_sn":  device.get("collectorSn") or None,
            },
        )

    async def async_step_manual(self, user_input=None) -> FlowResult:
        """Fallback: Manuelle SN-Eingabe (wird nach fehlgeschlagener Auto-Erkennung gezeigt)."""
        errors = {}

        if user_input is not None:
            sn = (user_input.get("device_sn") or "").strip()
            api_id = (user_input.get("api_id") or "").strip()
            api_secret = (user_input.get("api_secret") or "").strip()
            region = user_input.get("region", "europe")
            # Eingaben für erneute Anzeige merken
            self._api_id, self._api_secret, self._region = api_id, api_secret, region
            if not sn:
                errors["device_sn"] = "invalid_sn"
            else:
                await self.async_set_unique_id(f"{api_id}_{sn}")
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title="Dyness Battery",
                    data={
                        "api_id":     api_id,
                        "api_secret": api_secret,
                        "api_base":   API_REGIONS.get(region, API_REGIONS["europe"]),
                        "device_sn":  sn,
                        "dongle_sn":  (user_input.get("dongle_sn") or "").strip() or None,
                    },
                )
        elif self._discovery_failed:
            # Erstanzeige nach fehlgeschlagener Auto-Erkennung: Hinweis zeigen
            errors["base"] = "discovery_failed"

        schema = vol.Schema({
            vol.Required("api_id",     default=self._api_id     or ""): str,
            vol.Required("api_secret", default=self._api_secret or ""): str,
            vol.Required("region",     default=self._region or "europe"): vol.In(["europe", "apac"]),
            vol.Required("device_sn"): str,
            vol.Optional("dongle_sn", default=""): str,
        })

        return self.async_show_form(
            step_id="manual",
            data_schema=schema,
            errors=errors,
        )
