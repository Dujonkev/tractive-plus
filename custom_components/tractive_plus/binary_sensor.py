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
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import TractivePlusConfigEntry
from .coordinator import TractivePlusCoordinator
from .entity import TractivePlusEntity, async_add_new_objects

PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class TPBinaryDescription(BinarySensorEntityDescription):
    """Description d'un binary sensor Tractive Plus."""

    value_fn: Callable[[dict[str, Any]], Any]


TRACKER_BINARY: tuple[TPBinaryDescription, ...] = (
    TPBinaryDescription(
        key="in_power_saving_zone",
        translation_key="in_power_saving_zone",
        icon="mdi:home-map-marker",
        value_fn=lambda d: bool(d["pos"].get("power_saving_zone_id")),
    ),
    TPBinaryDescription(
        key="insurance_active",
        translation_key="insurance_active",
        entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:shield-check",
        value_fn=lambda d: d["subscription"].get("insurance_active"),
    ),
    TPBinaryDescription(
        key="subscription_recurring",
        translation_key="subscription_recurring",
        entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:autorenew",
        value_fn=lambda d: d["subscription"].get("recurring"),
    ),
)

PET_BINARY: tuple[TPBinaryDescription, ...] = (
    TPBinaryDescription(
        key="separation_phase",
        translation_key="separation_phase",
        icon="mdi:account-arrow-right",
        value_fn=lambda d: (
            (d.get("overview") or {}).get("separationPhaseStatus") or {}
        ).get("isPhaseOngoing"),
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
        return [
            TractivePlusBinarySensor(coordinator, kind, obj_id, desc)
            for desc in descriptions
        ]

    async_add_new_objects(entry, coordinator, async_add_entities, _build)

    known_geofences: set[tuple[str, str]] = set()

    @callback
    def _add_new_geofences() -> None:
        """Cree les entites des clotures, y compris celles ajoutees plus tard."""
        new_entities: list[BinarySensorEntity] = []
        for tracker_id, tdata in (coordinator.data or {}).get("trackers", {}).items():
            for gid, gdata in (tdata.get("geofences") or {}).items():
                key = (tracker_id, gid)
                if key in known_geofences:
                    continue
                known_geofences.add(key)
                new_entities.append(
                    TractiveGeofenceBinarySensor(coordinator, tracker_id, gid, gdata)
                )
        if new_entities:
            async_add_entities(new_entities)

    _add_new_geofences()
    entry.async_on_unload(coordinator.async_add_listener(_add_new_geofences))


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
        self._attr_unique_id = "%s_plus_%s" % (obj_id, description.key)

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
        self._attr_unique_id = "%s_plus_geofence_%s" % (tracker_id, geofence_id)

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
            "active": gf.get("active"),
            "fence_type": gf.get("fence_type"),
            "trigger": gf.get("trigger"),
            "radius": gf.get("radius"),
            "shape": gf.get("shape"),
            "home_flag": gf.get("home_flag"),
            "entered_at": gf.get("entered_at"),
        }
