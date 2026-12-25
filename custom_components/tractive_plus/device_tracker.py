"""Device tracker GPS autonome Tractive Plus (optionnel)."""

from __future__ import annotations

from typing import Any

from homeassistant.components.device_tracker import SourceType, TrackerEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import TractivePlusConfigEntry
from .coordinator import TractivePlusCoordinator
from .entity import TractivePlusEntity, async_add_new_objects

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: TractivePlusConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Ajoute un device_tracker GPS si le mode autonome est active dans les options."""
    coordinator = entry.runtime_data
    if not coordinator.enable_standalone:
        return

    def _build(kind: str, obj_id: str) -> list[TrackerEntity]:
        if kind != "trackers":
            return []
        return [TractivePlusDeviceTracker(coordinator, obj_id)]

    async_add_new_objects(entry, coordinator, async_add_entities, _build)


class TractivePlusDeviceTracker(TractivePlusEntity, TrackerEntity):
    """Tracker GPS autonome issu de device_pos_report / device_hw_report."""

    _attr_translation_key = "tracker"

    def __init__(
        self,
        coordinator: TractivePlusCoordinator,
        tracker_id: str,
    ) -> None:
        """Initialise le device tracker."""
        super().__init__(coordinator, "trackers", tracker_id)
        self._attr_unique_id = f"{tracker_id}_plus_tracker"

    @property
    def source_type(self) -> SourceType:
        """Type de source GPS."""
        return SourceType.GPS

    @property
    def _latlong(self) -> list[float] | None:
        pos = self._obj.get("pos") or {}
        latlong = pos.get("latlong")
        if (
            isinstance(latlong, list)
            and len(latlong) >= 2
            and isinstance(latlong[0], (int, float))
            and isinstance(latlong[1], (int, float))
        ):
            return [float(latlong[0]), float(latlong[1])]
        return None

    @property
    def latitude(self) -> float | None:
        """Latitude du tracker."""
        coords = self._latlong
        return coords[0] if coords is not None else None

    @property
    def longitude(self) -> float | None:
        """Longitude du tracker."""
        coords = self._latlong
        return coords[1] if coords is not None else None

    @property
    def location_accuracy(self) -> int:
        """Precision GPS en metres."""
        pos = self._obj.get("pos") or {}
        acc = pos.get("pos_uncertainty")
        if acc is None:
            acc = pos.get("accuracy")
        return int(round(acc)) if isinstance(acc, (int, float)) else 0

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Attributs de position complementaires.

        La batterie reste un attribut : Home Assistant retire la propriete
        `battery_level` des device_tracker en 2027.7.
        """
        pos = self._obj.get("pos") or {}
        level = (self._obj.get("hw") or {}).get("battery_level")
        return {
            "battery_level": int(level) if isinstance(level, (int, float)) else None,
            "altitude": pos.get("altitude"),
            "speed": pos.get("speed"),
            "course": pos.get("course"),
            "sensor_used": pos.get("sensor_used"),
        }
