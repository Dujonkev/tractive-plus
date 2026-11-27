"""Coordinateur Tractive Plus : interroge les endpoints ignores par le core."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Iterable
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_EMAIL, CONF_PASSWORD
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import TractivePlusApi, TractivePlusAuthError, TractivePlusError
from .const import DOMAIN, MAX_CONCURRENT_REQUESTS, SLOW_EVERY, UPDATE_INTERVAL

_LOGGER = logging.getLogger(__name__)


class TractivePlusCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Recupere les donnees Tractive non exposees par le composant officiel."""

    config_entry: ConfigEntry

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        """Initialise le coordinateur."""
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=UPDATE_INTERVAL,
            config_entry=entry,
        )
        self.api = TractivePlusApi(
            async_get_clientsession(hass),
            entry.data[CONF_EMAIL],
            entry.data[CONF_PASSWORD],
        )
        self._cycle = 0
        self._cache: dict[str, Any] = {}
        self._trackables: list[dict[str, Any]] | None = None
        # Limite le nombre d'appels simultanes pour menager l'API Tractive.
        self._semaphore = asyncio.Semaphore(MAX_CONCURRENT_REQUESTS)

    async def request(self, uri: str, aps: bool = False) -> Any:
        """Appel brut a l'API Tractive avec la session de Tractive Plus."""
        async with self._semaphore:
            return await self.api.request(uri, aps=aps)

    async def _safe(self, uri: str, aps: bool = False) -> Any:
        """Appel tolerant : None si l'endpoint echoue (sauf erreur d'auth)."""
        try:
            return await self.request(uri, aps=aps)
        except TractivePlusAuthError:
            raise
        except TractivePlusError as err:
            _LOGGER.debug("Endpoint %s indisponible: %s", uri, err)
            return None

    @staticmethod
    async def _gather(calls: Iterable[Awaitable[Any]]) -> list[Any]:
        """Execute des appels en parallele (le semaphore borne la concurrence)."""
        return list(await asyncio.gather(*calls))

    @staticmethod
    def _ids(items: Any) -> list[str]:
        """Extrait les `_id` d'une liste renvoyee par l'API (tolerant)."""
        if not isinstance(items, list):
            return []
        return [i["_id"] for i in items if isinstance(i, dict) and i.get("_id")]

    async def _fetch_trackables(self, user_id: str) -> list[dict[str, Any]]:
        """Animaux du compte ayant un tracker associe."""
        objects = await self.request("user/%s/trackable_objects" % user_id)
        pets = await self._gather(
            self._safe("trackable_object/%s" % oid) for oid in self._ids(objects)
        )
        return [
            {"pet": pet, "tracker_id": pet["device_id"]}
            for pet in pets
            if isinstance(pet, dict) and pet.get("device_id") and pet.get("details")
        ]

    async def _fetch_subscriptions(self, user_id: str) -> list[dict[str, Any]]:
        """Abonnements du compte (une seule fois par cycle lent)."""
        subs = await self._safe("user/%s/subscriptions" % user_id)
        details = await self._gather(
            self._safe("subscription/%s" % sid) for sid in self._ids(subs)
        )
        return [d for d in details if isinstance(d, dict)]

    @staticmethod
    def _subscription_for(
        subscriptions: list[dict[str, Any]], tracker_id: str
    ) -> dict[str, Any] | None:
        """Abonnement du tracker ; a defaut, un abonnement non rattache."""
        exact = [s for s in subscriptions if s.get("tracker_id") == tracker_id]
        if exact:
            return exact[0]
        loose = [s for s in subscriptions if s.get("tracker_id") is None]
        return loose[0] if loose else None

    async def _slow_tracker_data(
        self, tracker_id: str, subscriptions: list[dict[str, Any]]
    ) -> None:
        """Donnees peu changeantes : details, abonnement, zones."""
        details, geofences, zones = await self._gather(
            (
                self._safe("tracker/%s" % tracker_id),
                self._safe("tracker/%s/geofences" % tracker_id),
                self._safe("tracker/%s/power_saving_zones" % tracker_id),
            )
        )
        self._cache["details_%s" % tracker_id] = details
        self._cache["sub_%s" % tracker_id] = self._subscription_for(
            subscriptions, tracker_id
        )
        self._cache["gf_ids_%s" % tracker_id] = self._ids(geofences)

        zone_ids = self._ids(zones)
        zone_details = await self._gather(
            self._safe("power_saving_zone/%s" % zid) for zid in zone_ids
        )
        self._cache["psz_%s" % tracker_id] = {
            zid: detail
            for zid, detail in zip(zone_ids, zone_details, strict=True)
            if detail
        }

    async def _async_update_data(self) -> dict[str, Any]:
        try:
            return await self._update()
        except TractivePlusAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except TractivePlusError as err:
            raise UpdateFailed(str(err)) from err

    async def _tracker_and_pet(
        self, item: dict[str, Any], refresh_slow: bool, subscriptions: list[dict[str, Any]]
    ) -> tuple[str, dict[str, Any], str, dict[str, Any]]:
        """Donnees d'un couple tracker / animal."""
        tracker_id = item["tracker_id"]
        pet = item["pet"]
        pet_id = pet["_id"]

        if refresh_slow or "details_%s" % tracker_id not in self._cache:
            await self._slow_tracker_data(tracker_id, subscriptions)

        gf_ids = self._cache.get("gf_ids_%s" % tracker_id, [])
        hw, pos, overview, *gf_details = await self._gather(
            (
                self._safe("device_hw_report/%s/" % tracker_id),
                self._safe("device_pos_report/%s" % tracker_id),
                self._safe("pet/%s/health/overview" % pet_id, aps=True),
                *(self._safe("geofence/%s" % gid) for gid in gf_ids),
            )
        )
        geofences = {
            gid: detail
            for gid, detail in zip(gf_ids, gf_details, strict=True)
            if isinstance(detail, dict) and not detail.get("deleted_at")
        }
        if isinstance(overview, dict):
            overview = overview.get("content", overview)

        tracker = {
            "hw": hw if isinstance(hw, dict) else {},
            "pos": pos if isinstance(pos, dict) else {},
            "details": self._cache.get("details_%s" % tracker_id) or {},
            "subscription": self._cache.get("sub_%s" % tracker_id) or {},
            "geofences": geofences,
            "psz": self._cache.get("psz_%s" % tracker_id) or {},
            "pet_id": pet_id,
            "pet_name": (pet.get("details") or {}).get("name"),
        }
        pet_data = {
            "overview": overview if isinstance(overview, dict) else {},
            "trackable": pet,
            "tracker_id": tracker_id,
        }
        return tracker_id, tracker, pet_id, pet_data

    async def _update(self) -> dict[str, Any]:
        user_id = await self.api.user_id()

        slow = self._cycle % SLOW_EVERY == 0
        self._cycle += 1

        if slow or self._trackables is None:
            self._trackables = await self._fetch_trackables(user_id)

        need_slow = slow or any(
            "details_%s" % t["tracker_id"] not in self._cache for t in self._trackables
        )
        subscriptions = await self._fetch_subscriptions(user_id) if need_slow else []

        results = await self._gather(
            self._tracker_and_pet(item, slow, subscriptions)
            for item in self._trackables
        )

        out: dict[str, Any] = {"trackers": {}, "pets": {}}
        for tracker_id, tracker, pet_id, pet_data in results:
            out["trackers"][tracker_id] = tracker
            out["pets"][pet_id] = pet_data
        return out

    def device_info(self, tracker_id: str) -> DeviceInfo:
        """Appareil Tractive Plus (un par tracker, nomme d'apres l'animal)."""
        tracker = (self.data or {}).get("trackers", {}).get(tracker_id, {})
        details = tracker.get("details") or {}
        return DeviceInfo(
            identifiers={(DOMAIN, tracker_id)},
            name=tracker.get("pet_name") or "Tracker %s" % tracker_id,
            manufacturer="Tractive",
            model=details.get("model_number") or details.get("hw_edition"),
            sw_version=details.get("fw_version"),
            serial_number=tracker_id,
        )

    def pet_tracker_id(self, pet_id: str) -> str | None:
        """Tracker associe a un animal."""
        return (self.data or {}).get("pets", {}).get(pet_id, {}).get("tracker_id")

    def geofences(self, tracker_id: str) -> dict[str, Any]:
        """Liste des cloture virtuelles connues pour un tracker."""
        return (self.data or {}).get("trackers", {}).get(tracker_id, {}).get(
            "geofences", {}
        )

    def tracker_ids(self) -> set[str]:
        """Trackers actuellement connus."""
        return set((self.data or {}).get("trackers", {}))
