"""Asynchroner TCP-Listener für den Dyness WiFi-Logger (Standardport 5005)."""
from __future__ import annotations

import asyncio
import ipaddress
import logging
import time
from typing import TYPE_CHECKING, Callable, List, Optional, Set

from homeassistant.components.network import async_get_adapters

from .protocol import (
    OP_CONFIG,
    OP_LOGIN,
    OP_UPLOAD,
    FieldError,
    Frame,
    FrameBuffer,
    FrameError,
    endpoint_replies,
    parse_upload,
)
from .store import LocalStore, MultiLocalStore

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

_LOGGER = logging.getLogger(__name__)

DEFAULT_PORT = 5005
CYCLE_QUIET_S = 15
READ_SIZE = 65536

UpdateCallback = Callable[[], None]


async def _get_allowed_networks(
    hass: Optional[HomeAssistant],
) -> list[ipaddress.IPv4Network | ipaddress.IPv6Network]:
    """Erlaubt lokale Loopback- und private Netze (inkl. IoT-VLANs), blockiert öffentliches Internet."""
    networks: list[ipaddress.IPv4Network | ipaddress.IPv6Network] = [
        ipaddress.ip_network("127.0.0.0/8"),
        ipaddress.ip_network("::1/128"),
        ipaddress.ip_network("10.0.0.0/8"),
        ipaddress.ip_network("172.16.0.0/12"),
        ipaddress.ip_network("192.168.0.0/16"),
        ipaddress.ip_network("fc00::/7"),
        ipaddress.ip_network("fe80::/10"),
    ]
    if hass is not None:
        try:
            adapters = await async_get_adapters(hass)
            for adapter in adapters:
                if not adapter.get("enabled", False):
                    continue
                for ip_info in adapter.get("ipv4", []):
                    addr = ip_info.get("address")
                    prefix = ip_info.get("network_prefix")
                    if addr and prefix is not None:
                        net = ipaddress.ip_network(f"{addr}/{prefix}", strict=False)
                        if net not in networks:
                            networks.append(net)
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug("Could not read HA network adapters: %s", err)

    return networks


class LoggerListener:
    """Lauscht auf lokale TCP-Pakete des Dyness WiFi-Dongles."""

    def __init__(
        self,
        store: LocalStore | MultiLocalStore,
        *,
        bind_host: str = "0.0.0.0",
        port: int = DEFAULT_PORT,
        on_update: Optional[UpdateCallback] = None,
        hass: Optional[HomeAssistant] = None,
    ) -> None:
        self.store = store
        self.bind_host = bind_host
        self.port = port
        self.on_update = on_update
        self.hass = hass
        self.connected_peers: List[str] = []
        self._server: Optional[asyncio.AbstractServer] = None
        self._tasks: Set[asyncio.Task] = set()
        self._quiet_timer: Optional[asyncio.TimerHandle] = None
        self._allowed_networks: list[
            ipaddress.IPv4Network | ipaddress.IPv6Network
        ] = []

    async def start(self) -> None:
        self._allowed_networks = await _get_allowed_networks(self.hass)
        self._server = await asyncio.start_server(
            self._accept, self.bind_host, self.port, reuse_address=True
        )
        _LOGGER.info(
            "Dyness Lokal-Listener gestartet auf %s:%s (erlaubte Subnetze: %s)",
            self.bind_host,
            self.port,
            ", ".join(str(n) for n in self._allowed_networks),
        )

    async def stop(self) -> None:
        if self._quiet_timer is not None:
            self._quiet_timer.cancel()
        if self._server is not None:
            self._server.close()
            await self._server.wait_closed()
            self._server = None
        for task in list(self._tasks):
            task.cancel()
        if self._tasks:
            await asyncio.gather(*self._tasks, return_exceptions=True)

    def _is_peer_allowed(self, peer_ip: str) -> bool:
        if not self._allowed_networks:
            return True
        try:
            addr = ipaddress.ip_address(peer_ip)
            if isinstance(addr, ipaddress.IPv6Address) and addr.ipv4_mapped:
                addr = addr.ipv4_mapped
            return any(addr in net for net in self._allowed_networks)
        except ValueError:
            return False

    async def _accept(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        peername = writer.get_extra_info("peername")
        peer_ip = peername[0] if isinstance(peername, tuple) and peername else None
        peer = f"{peername[0]}:{peername[1]}" if peername else "?"

        if peer_ip is None or not self._is_peer_allowed(peer_ip):
            _LOGGER.warning(
                "Unzulässige Verbindung auf Port %s von %s blockiert (nicht im lokalen HA-Subnetz)",
                self.port,
                peer,
            )
            try:
                writer.close()
                await writer.wait_closed()
            except (OSError, asyncio.CancelledError, RuntimeError):
                pass
            return

        task = asyncio.current_task()
        if task is not None:
            self._tasks.add(task)
        self.connected_peers.append(peer)
        _LOGGER.info("Dyness Logger verbunden von %s", peer)
        try:
            await self._endpoint(reader, writer, peer)
        except asyncio.CancelledError:
            raise
        except Exception:  # noqa: BLE001
            _LOGGER.exception("Dyness Logger-Session %s fehlgeschlagen", peer)
        finally:
            if peer in self.connected_peers:
                self.connected_peers.remove(peer)
            try:
                writer.close()
                await writer.wait_closed()
            except (OSError, asyncio.CancelledError, RuntimeError):
                pass
            _LOGGER.info("Dyness Logger %s getrennt", peer)
            if task is not None:
                self._tasks.discard(task)

    async def _endpoint(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter, peer: str) -> None:
        buffer = FrameBuffer()
        while True:
            try:
                data = await asyncio.wait_for(reader.read(READ_SIZE), self.store.timeout_s)
            except asyncio.TimeoutError:
                _LOGGER.debug("Dyness Logger %s inaktiv für %ss, schließe Verbindung", peer, self.store.timeout_s)
                return
            if not data:
                return
            try:
                frames = buffer.feed(data)
            except FrameError as exc:
                _LOGGER.warning("Dyness Logger %s ungültiger Frame (%s), schließe Verbindung", peer, exc)
                return
            for frame in frames:
                now = time.time()
                self._observe(peer, frame, now)
                replies = endpoint_replies(frame, int(now * 1000))
                for reply in replies:
                    writer.write(reply)
                await writer.drain()

    def _observe(self, peer: str, frame: Frame, now: float) -> None:
        if frame.opcode == OP_LOGIN:
            _LOGGER.debug("Dyness Logger %s Login (SN %s)", peer, frame.serial)
            return
        if frame.opcode not in (OP_UPLOAD, OP_CONFIG):
            return
        try:
            upload = parse_upload(frame)
        except FieldError as exc:
            _LOGGER.warning("Dyness Logger %s: Frame %s nicht parsbar (%s)", peer, frame.opcode_hex, exc)
            return
        _LOGGER.debug(
            "Dyness Lokal %s %s (%s): %d Felder empfangen",
            frame.serial, frame.opcode_hex, upload.name, len(upload.fields),
        )
        events = self.store.ingest(frame.serial, upload, now)
        for event in events:
            if event.get("event") == "cycle_complete" and self.on_update is not None:
                self.on_update()
        if frame.opcode == OP_UPLOAD:
            self._arm_quiet_timer()

    def _arm_quiet_timer(self) -> None:
        if self._quiet_timer is not None:
            self._quiet_timer.cancel()
        self._quiet_timer = asyncio.get_running_loop().call_later(CYCLE_QUIET_S, self._quiet)

    def _quiet(self) -> None:
        self._quiet_timer = None
        if self.store.finish_cycle() and self.on_update is not None:
            self.on_update()

