"""Binary sensors Tractive Plus."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import TractivePlusConfigEntry
from .const import DOMAIN
from .coordinator import TractivePlusCoordinator
from .entity import TractivePlusEntity, async_add_new_objects

PARALLEL_UPDATES = 0


def _as_bool(value: Any) -> bool | None:
    """Normalise un booleen ou une chaine on/off en bool."""
    if value is None:
        return None
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        low = value.strip().lower()
        if low in ("on", "true", "1"):
            return True
        if low in ("off", "false", "0"):
            return False
        return None
    return bool(value)


@dataclass(frozen=True, kw_only=True)
class TPBinaryDescription(BinarySensorEntityDescription):
    """Description d'un binary sensor Tractive Plus."""

    value_fn: Callable[[dict[str, Any]], Any]


TRACKER_BINARY: tuple[TPBinaryDescription, ...] = (
    TPBinaryDescription(
        key="in_power_saving_zone",
        translation_key="in_power_saving_zone",
        value_fn=lambda d: bool(d["pos"].get("power_saving_zone_id")),
    ),
    TPBinaryDescription(
        key="battery_save_mode",
        translation_key="battery_save_mode",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: _as_bool(d["details"].get("battery_save_mode")),
    ),
    TPBinaryDescription(
        key="insurance_active",
        translation_key="insurance_active",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d["subscription"].get("insurance_active"),
    ),
    TPBinaryDescription(
        key="subscription_recurring",
        translation_key="subscription_recurring",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d["subscription"].get("recurring"),
    ),
)

PET_BINARY: tuple[TPBinaryDescription, ...] = (
    TPBinaryDescription(
        key="separation_phase",
        translation_key="separation_phase",
        value_fn=lambda d: ((d.get("overview") or {}).get("separationPhaseStatus") or {}).get(
            "isPhaseOngoing"
        ),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: TractivePlusConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Ajoute les binary sensors Tractive Plus."""
    coordinator = entry.runtime_data

    def _build(kind: str, obj_id: str) -> list[BinarySensorEntity]:
        descriptions = TRACKER_BINARY if kind == "trackers" else PET_BINARY
        return [TractivePlusBinarySensor(coordinator, kind, obj_id, desc) for desc in descriptions]

    async_add_new_objects(entry, coordinator, async_add_entities, _build)

    known_geofences: set[tuple[str, str]] = set()

    @callback
    def _sync_geofences() -> None:
        """Cree les nouvelles clotures et retire celles supprimees du registre."""
        new_entities: list[BinarySensorEntity] = []
        ent_reg = er.async_get(hass)
        for tracker_id, tdata in (coordinator.data or {}).get("trackers", {}).items():
            current_gfs = tdata.get("geofences") or {}
            for gid, gdata in current_gfs.items():
                key = (tracker_id, gid)
                if key in known_geofences:
                    continue
                known_geofences.add(key)
                new_entities.append(
                    TractiveGeofenceBinarySensor(coordinator, tracker_id, gid, gdata)
                )

            if tdata.get("geofences_valid"):
                prefix = f"{tracker_id}_plus_geofence_"
                for reg_entry in er.async_entries_for_config_entry(ent_reg, entry.entry_id):
                    if (
                        reg_entry.domain == "binary_sensor"
                        and reg_entry.platform == DOMAIN
                        and reg_entry.unique_id.startswith(prefix)
                    ):
                        gid = reg_entry.unique_id.removeprefix(prefix)
                        if gid not in current_gfs:
                            ent_reg.async_remove(reg_entry.entity_id)
                            known_geofences.discard((tracker_id, gid))

        if new_entities:
            async_add_entities(new_entities)

    _sync_geofences()
    entry.async_on_unload(coordinator.async_add_listener(_sync_geofences))


class TractivePlusBinarySensor(TractivePlusEntity, BinarySensorEntity):
    """Binary sensor Tractive Plus."""

    entity_description: TPBinaryDescription

    def __init__(
        self,
        coordinator: TractivePlusCoordinator,
        kind: str,
        obj_id: str,
        description: TPBinaryDescription,
    ) -> None:
        """Initialise le binary sensor."""
        super().__init__(coordinator, kind, obj_id)
        self.entity_description = description
        self._attr_unique_id = f"{obj_id}_plus_{description.key}"

    @property
    def is_on(self) -> bool | None:
        """Etat du binary sensor."""
        try:
            value = self.entity_description.value_fn(self._obj)
        except (KeyError, TypeError, ValueError):
            return None
        return None if value is None else bool(value)


class TractiveGeofenceBinarySensor(TractivePlusEntity, BinarySensorEntity):
    """Presence dans une cloture virtuelle Tractive."""

    _attr_translation_key = "geofence"
    _attr_icon = "mdi:map-marker-radius"
    _attr_device_class = BinarySensorDeviceClass.PRESENCE

    def __init__(
        self,
        coordinator: TractivePlusCoordinator,
        tracker_id: str,
        geofence_id: str,
        geofence: dict[str, Any],
    ) -> None:
        """Initialise le capteur de cloture."""
        super().__init__(coordinator, "trackers", tracker_id)
        self._tracker_id = tracker_id
        self._geofence_id = geofence_id
        name = (geofence.get("name") or geofence_id).strip()
        self._attr_translation_placeholders = {"name": name}
        self._attr_unique_id = f"{tracker_id}_plus_geofence_{geofence_id}"

    @callback
    def _handle_coordinator_update(self) -> None:
        """Met a jour le nom affiche si la cloture a ete renommee dans Tractive."""
        gf = self._geofence
        if gf:
            name = (gf.get("name") or self._geofence_id).strip()
            if name != self._attr_translation_placeholders.get("name"):
                self._attr_translation_placeholders = {"name": name}
                # Home Assistant met le nom traduit en cache : on l'oublie pour
                # que le nouveau nom de la clôture s'affiche.
                self.__dict__.pop("name", None)
        super()._handle_coordinator_update()

    @property
    def _geofence(self) -> dict[str, Any]:
        return self.coordinator.geofences(self._tracker_id).get(self._geofence_id, {})

    @property
    def available(self) -> bool:
        """Indisponible si la cloture a ete supprimee."""
        return super().available and bool(self._geofence)

    @property
    def is_on(self) -> bool | None:
        """Vrai si l'animal est dans la zone."""
        if not self._geofence:
            return None
        return self._geofence.get("entered_at") is not None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Details de la cloture."""
        gf = self._geofence
        return {
            "name": (gf.get("name") or self._geofence_id).strip() if gf else None,
            "active": gf.get("active"),
            "fence_type": gf.get("fence_type"),
            "trigger": gf.get("trigger"),
            "radius": gf.get("radius"),
            "shape": gf.get("shape"),
            "home_flag": gf.get("home_flag"),
            "entered_at": gf.get("entered_at"),
        }
