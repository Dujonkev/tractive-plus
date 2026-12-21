"""Interrupteurs de commande Tractive Plus (suivi en direct, LED, buzzer)."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity, SwitchEntityDescription
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import TractivePlusConfigEntry
from .api import TractivePlusError
from .const import DOMAIN
from .coordinator import TractivePlusCoordinator
from .entity import TractivePlusEntity, async_add_new_objects

PARALLEL_UPDATES = 1

TRACKER_SWITCHES: tuple[SwitchEntityDescription, ...] = (
    SwitchEntityDescription(
        key="live_tracking",
        translation_key="live_tracking",
    ),
    SwitchEntityDescription(
        key="led_control",
        translation_key="led_control",
    ),
    SwitchEntityDescription(
        key="buzzer_control",
        translation_key="buzzer_control",
    ),
)


def _command_state(tracker: dict[str, Any], key: str) -> bool | None:
    """Extrait l'etat d'une commande depuis le rapport materiel ou les details."""
    for section in ("hw", "details"):
        raw = (tracker.get(section) or {}).get(key)
        if isinstance(raw, dict) and "active" in raw:
            return bool(raw["active"])
        if isinstance(raw, bool):
            return raw
    return None


async def async_setup_entry(
    hass: HomeAssistant,
    entry: TractivePlusConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Ajoute les interrupteurs de commande pour chaque tracker."""
    coordinator = entry.runtime_data

    def _build(kind: str, obj_id: str) -> list[SwitchEntity]:
        if kind != "trackers":
            return []
        return [TractivePlusSwitch(coordinator, obj_id, desc) for desc in TRACKER_SWITCHES]

    async_add_new_objects(entry, coordinator, async_add_entities, _build)


class TractivePlusSwitch(TractivePlusEntity, SwitchEntity):
    """Interrupteur de commande d'un tracker Tractive."""

    def __init__(
        self,
        coordinator: TractivePlusCoordinator,
        tracker_id: str,
        description: SwitchEntityDescription,
    ) -> None:
        """Initialise l'interrupteur."""
        super().__init__(coordinator, "trackers", tracker_id)
        self.entity_description = description
        self._attr_unique_id = f"{tracker_id}_plus_{description.key}"
        self._optimistic_state: bool | None = None

    @callback
    def _handle_coordinator_update(self) -> None:
        """Synchronise l'etat depuis les donnees du coordinateur."""
        if _command_state(self._obj, self.entity_description.key) is not None:
            self._optimistic_state = None
        super()._handle_coordinator_update()

    @property
    def is_on(self) -> bool | None:
        """Indique si la commande est active."""
        if self._optimistic_state is not None:
            return self._optimistic_state
        return _command_state(self._obj, self.entity_description.key)

    async def _async_set(self, enabled: bool) -> None:
        """Envoie la commande au tracker puis rafraichit le coordinateur."""
        command = self.entity_description.key
        try:
            await self.coordinator.async_set_command(self._obj_id, command, enabled)
        except TractivePlusError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="command_failed",
                translation_placeholders={"command": command, "error": str(err)},
            ) from err
        self._optimistic_state = enabled
        self.async_write_ha_state()
        await self.coordinator.async_request_refresh()

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Active la commande."""
        await self._async_set(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Desactive la commande."""
        await self._async_set(False)
