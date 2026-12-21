"""Coordinateur Tractive Plus : interroge les endpoints ignores par le core."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Iterable
from datetime import timedelta
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_EMAIL, CONF_PASSWORD, CONF_SCAN_INTERVAL
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import TractivePlusApi, TractivePlusAuthError, TractivePlusError
from .const import (
    CONF_ENABLE_HEALTH,
    CONF_ENABLE_STANDALONE,
    CONF_SLOW_MULTIPLIER,
    DEFAULT_ENABLE_HEALTH,
    DEFAULT_ENABLE_STANDALONE,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_SLOW_MULTIPLIER,
    DOMAIN,
    MAX_CONCURRENT_REQUESTS,
)

_LOGGER = logging.getLogger(__name__)

_CACHE_PREFIXES = ("details_", "sub_", "gf_ids_", "psz_")


class TractivePlusCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Recupere les donnees Tractive non exposees par le composant officiel."""

    config_entry: ConfigEntry

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        """Initialise le coordinateur."""
        scan_interval = int(entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL))
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(seconds=scan_interval),
            config_entry=entry,
        )
        # Limite le nombre d'appels simultanes pour menager l'API Tractive.
        self._semaphore = asyncio.Semaphore(MAX_CONCURRENT_REQUESTS)
        self.api = TractivePlusApi(
            async_get_clientsession(hass),
            entry.data[CONF_EMAIL],
            entry.data[CONF_PASSWORD],
            semaphore=self._semaphore,
        )
        self._slow_every = max(
            1, int(entry.options.get(CONF_SLOW_MULTIPLIER, DEFAULT_SLOW_MULTIPLIER))
        )
        self._enable_health = bool(entry.options.get(CONF_ENABLE_HEALTH, DEFAULT_ENABLE_HEALTH))
        self.enable_standalone = bool(
            entry.options.get(CONF_ENABLE_STANDALONE, DEFAULT_ENABLE_STANDALONE)
        )
        self._cycle = 0
        self._cache: dict[str, Any] = {}
        self._trackables: list[dict[str, Any]] | None = None

    async def request(self, uri: str, aps: bool = False, *, max_bytes: int | None = None) -> Any:
        """Appel brut a l'API Tractive avec la session de Tractive Plus."""
        if max_bytes is not None:
            return await self.api.request(uri, aps=aps, max_bytes=max_bytes)
        return await self.api.request(uri, aps=aps)

    async def async_set_command(self, tracker_id: str, command: str, enabled: bool) -> Any:
        """Envoie une commande on/off a un tracker Tractive."""
        return await self.api.async_set_command(tracker_id, command, enabled)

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
        objects = await self.request(f"user/{user_id}/trackable_objects")
        pets = await self._gather(
            self._safe(f"trackable_object/{oid}") for oid in self._ids(objects)
        )
        return [
            {"pet": pet, "tracker_id": pet["device_id"]}
            for pet in pets
            if isinstance(pet, dict) and pet.get("device_id") and pet.get("details")
        ]

    async def _fetch_subscriptions(self, user_id: str) -> list[dict[str, Any]] | None:
        """Abonnements du compte (une seule fois par cycle lent)."""
        subs = await self._safe(f"user/{user_id}/subscriptions")
        if subs is None:
            return None
        sub_ids = self._ids(subs)
        if not sub_ids:
            return []
        details = await self._gather(self._safe(f"subscription/{sid}") for sid in sub_ids)
        valid = [d for d in details if isinstance(d, dict)]
        return valid if valid else None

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
        self, tracker_id: str, subscriptions: list[dict[str, Any]] | None
    ) -> None:
        """Donnees peu changeantes : details, abonnement, zones.

        En cas d'erreur transitoire (None), on conserve la valeur precedente en cache.
        """
        details, geofences, zones = await self._gather(
            (
                self._safe(f"tracker/{tracker_id}"),
                self._safe(f"tracker/{tracker_id}/geofences"),
                self._safe(f"tracker/{tracker_id}/power_saving_zones"),
            )
        )
        if details is not None:
            self._cache[f"details_{tracker_id}"] = details

        if subscriptions is not None:
            sub = self._subscription_for(subscriptions, tracker_id)
            if sub is not None:
                self._cache[f"sub_{tracker_id}"] = sub

        if geofences is not None:
            self._cache[f"gf_ids_{tracker_id}"] = self._ids(geofences)

        if zones is not None:
            zone_ids = self._ids(zones)
            if not zone_ids:
                self._cache[f"psz_{tracker_id}"] = {}
            else:
                zone_details = await self._gather(
                    self._safe(f"power_saving_zone/{zid}") for zid in zone_ids
                )
                prev_psz = self._cache.get(f"psz_{tracker_id}") or {}
                new_psz: dict[str, Any] = {}
                for zid, detail in zip(zone_ids, zone_details, strict=True):
                    if detail is not None:
                        new_psz[zid] = detail
                    elif zid in prev_psz:
                        new_psz[zid] = prev_psz[zid]
                if new_psz:
                    self._cache[f"psz_{tracker_id}"] = new_psz

    def _prune_cache(self, active_tracker_ids: set[str]) -> None:
        """Supprime du cache les entrees des trackers qui ne sont plus sur le compte."""
        for key in list(self._cache):
            for prefix in _CACHE_PREFIXES:
                if key.startswith(prefix):
                    tid = key.removeprefix(prefix)
                    if tid not in active_tracker_ids:
                        del self._cache[key]
                    break

    async def _async_update_data(self) -> dict[str, Any]:
        try:
            return await self._update()
        except TractivePlusAuthError as err:
            raise ConfigEntryAuthFailed(
                translation_domain=DOMAIN,
                translation_key="auth_failed",
                translation_placeholders={"error": str(err)},
            ) from err
        except TractivePlusError as err:
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="update_failed",
                translation_placeholders={"error": str(err)},
            ) from err

    async def _tracker_and_pet(
        self,
        item: dict[str, Any],
        refresh_slow: bool,
        subscriptions: list[dict[str, Any]] | None,
    ) -> tuple[str, dict[str, Any], str, dict[str, Any]]:
        """Donnees d'un couple tracker / animal."""
        tracker_id = item["tracker_id"]
        pet = item["pet"]
        pet_id = pet["_id"]

        if refresh_slow or f"details_{tracker_id}" not in self._cache:
            await self._slow_tracker_data(tracker_id, subscriptions)

        raw_gf_ids = self._cache.get(f"gf_ids_{tracker_id}")
        gf_ids = raw_gf_ids if isinstance(raw_gf_ids, list) else []

        calls: list[Awaitable[Any]] = [
            self._safe(f"device_hw_report/{tracker_id}/"),
            self._safe(f"device_pos_report/{tracker_id}"),
        ]
        if self._enable_health:
            calls.append(self._safe(f"pet/{pet_id}/health/overview", aps=True))
        calls.extend(self._safe(f"geofence/{gid}") for gid in gf_ids)

        gathered = await self._gather(calls)
        hw = gathered[0]
        pos = gathered[1]
        if self._enable_health:
            overview = gathered[2]
            gf_details = gathered[3:]
            fast_results = (hw, pos, overview)
        else:
            overview = None
            gf_details = gathered[2:]
            fast_results = (hw, pos)

        if all(not isinstance(r, dict) for r in fast_results):
            raise TractivePlusError(
                f"Aucun endpoint rapide disponible pour le tracker {tracker_id}"
            )

        geofences_valid = isinstance(raw_gf_ids, list) and all(
            isinstance(detail, dict) for detail in gf_details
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
            "details": self._cache.get(f"details_{tracker_id}") or {},
            "subscription": self._cache.get(f"sub_{tracker_id}") or {},
            "geofences": geofences,
            "geofences_valid": geofences_valid,
            "psz": self._cache.get(f"psz_{tracker_id}") or {},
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

        slow = self._cycle % self._slow_every == 0

        if slow or self._trackables is None:
            self._trackables = await self._fetch_trackables(user_id)

        active_tracker_ids = {t["tracker_id"] for t in self._trackables}
        self._prune_cache(active_tracker_ids)

        need_slow = slow or any(
            f"details_{t['tracker_id']}" not in self._cache for t in self._trackables
        )
        subscriptions = await self._fetch_subscriptions(user_id) if need_slow else None

        results = await self._gather(
            self._tracker_and_pet(item, slow, subscriptions) for item in self._trackables
        )

        out: dict[str, Any] = {"trackers": {}, "pets": {}}
        for tracker_id, tracker, pet_id, pet_data in results:
            out["trackers"][tracker_id] = tracker
            out["pets"][pet_id] = pet_data

        self._cycle += 1
        return out

    def device_info(self, tracker_id: str) -> DeviceInfo:
        """Appareil Tractive Plus (un par tracker, nomme d'apres l'animal)."""
        tracker = (self.data or {}).get("trackers", {}).get(tracker_id, {})
        details = tracker.get("details") or {}
        return DeviceInfo(
            identifiers={(DOMAIN, tracker_id)},
            name=tracker.get("pet_name") or f"Tracker {tracker_id}",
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
        return (self.data or {}).get("trackers", {}).get(tracker_id, {}).get("geofences", {})

    def tracker_ids(self) -> set[str]:
        """Trackers actuellement connus."""
        return set((self.data or {}).get("trackers", {}))
