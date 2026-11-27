"""Entite de base Tractive Plus."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import callback
from homeassistant.helpers.entity import Entity
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .coordinator import TractivePlusCoordinator


class TractivePlusEntity(CoordinatorEntity[TractivePlusCoordinator]):
    """Entite rattachee a un tracker ("trackers") ou a un animal ("pets")."""

    _attr_has_entity_name = True

    def __init__(
        self, coordinator: TractivePlusCoordinator, kind: str, obj_id: str
    ) -> None:
        """Initialise l'entite."""
        super().__init__(coordinator)
        self._kind = kind
        self._obj_id = obj_id
        tracker_id = (
            obj_id if kind == "trackers" else coordinator.pet_tracker_id(obj_id)
        )
        if tracker_id:
            self._attr_device_info = coordinator.device_info(tracker_id)

    @property
    def _obj(self) -> dict[str, Any]:
        return (self.coordinator.data or {}).get(self._kind, {}).get(self._obj_id, {})

    @property
    def available(self) -> bool:
        """Indisponible si le tracker / l'animal n'est plus renvoye par l'API."""
        return super().available and bool(self._obj)


def async_add_new_objects(
    entry: ConfigEntry,
    coordinator: TractivePlusCoordinator,
    add_entities: Callable[[list[Entity]], None],
    build: Callable[[str, str], Iterable[Entity]],
) -> None:
    """Cree les entites des trackers / animaux, y compris ceux ajoutes plus tard.

    `build(kind, obj_id)` renvoie les entites d'un objet ("trackers" ou "pets").
    """
    known: set[tuple[str, str]] = set()

    @callback
    def _check() -> None:
        new: list[Entity] = []
        for kind in ("trackers", "pets"):
            for obj_id in (coordinator.data or {}).get(kind, {}):
                if (kind, obj_id) in known:
                    continue
                known.add((kind, obj_id))
                new.extend(build(kind, obj_id))
        if new:
            add_entities(new)

    _check()
    entry.async_on_unload(coordinator.async_add_listener(_check))
