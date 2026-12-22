"""Entites evenement Tractive Plus (entree / sortie de cloture virtuelle)."""

from __future__ import annotations

from homeassistant.components.event import EventEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import TractivePlusConfigEntry
from .coordinator import TractivePlusCoordinator
from .entity import TractivePlusEntity, async_add_new_objects

PARALLEL_UPDATES = 0

EVENT_ENTERED = "entered"
EVENT_EXITED = "exited"


async def async_setup_entry(
    hass: HomeAssistant,
    entry: TractivePlusConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Ajoute une entite evenement de cloture virtuelle par tracker."""
    coordinator = entry.runtime_data

    def _build(kind: str, obj_id: str) -> list[EventEntity]:
        if kind != "trackers":
            return []
        return [TractiveGeofenceEventEntity(coordinator, obj_id)]

    async_add_new_objects(entry, coordinator, async_add_entities, _build)


class TractiveGeofenceEventEntity(TractivePlusEntity, EventEntity):
    """Emet un evenement entered / exited quand l'animal franchit une cloture."""

    _attr_translation_key = "geofence_event"
    _attr_event_types = [EVENT_ENTERED, EVENT_EXITED]

    def __init__(
        self,
        coordinator: TractivePlusCoordinator,
        tracker_id: str,
    ) -> None:
        """Initialise l'entite evenement avec l'etat initial des clotures."""
        super().__init__(coordinator, "trackers", tracker_id)
        self._attr_unique_id = f"{tracker_id}_plus_geofence_event"
        self._prev_inside: dict[str, bool] = {
            gid: (gdata.get("entered_at") is not None)
            for gid, gdata in coordinator.geofences(tracker_id).items()
        }

    @callback
    def _handle_coordinator_update(self) -> None:
        """Detecte les transitions entree / sortie sur chaque cloture."""
        current = self.coordinator.geofences(self._obj_id)
        for gid, gdata in current.items():
            inside = gdata.get("entered_at") is not None
            if gid in self._prev_inside and self._prev_inside[gid] != inside:
                gf_name = (gdata.get("name") or gid).strip()
                event_type = EVENT_ENTERED if inside else EVENT_EXITED
                self._trigger_event(
                    event_type,
                    {
                        "geofence_id": gid,
                        "geofence_name": gf_name,
                    },
                )
            self._prev_inside[gid] = inside

        if self._obj.get("geofences_valid"):
            for gid in list(self._prev_inside):
                if gid not in current:
                    del self._prev_inside[gid]

        super()._handle_coordinator_update()
