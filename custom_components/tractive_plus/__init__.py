"""Tractive Plus : capteurs Tractive supplementaires."""

from __future__ import annotations

import base64
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.const import CONF_EMAIL, CONF_PASSWORD, Platform
from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse
from homeassistant.exceptions import ConfigEntryAuthFailed, HomeAssistantError
from homeassistant.helpers import config_validation as cv, device_registry as dr
from homeassistant.helpers.service import async_register_admin_service
from homeassistant.helpers.typing import ConfigType

from .api import TractivePlusError
from .const import DOMAIN, MAX_PROBE_BINARY_BYTES
from .coordinator import TractivePlusCoordinator
from .frontend import async_register_card

PLATFORMS = [
    Platform.BINARY_SENSOR,
    Platform.DEVICE_TRACKER,
    Platform.EVENT,
    Platform.IMAGE,
    Platform.SENSOR,
    Platform.SWITCH,
]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

type TractivePlusConfigEntry = ConfigEntry[TractivePlusCoordinator]

PROBE_SCHEMA = vol.Schema(
    {
        vol.Required("path"): cv.string,
        vol.Optional("aps", default=False): cv.boolean,
        vol.Optional("config_entry_id"): cv.string,
    }
)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Enregistre le service probe (reserve aux administrateurs) et la carte."""
    await async_register_card(hass)

    async def _probe(call: ServiceCall) -> dict[str, Any]:
        """Interroge un endpoint Tractive et renvoie la reponse (jamais journalisee)."""
        entry_id = call.data.get("config_entry_id")
        entries = [
            e
            for e in hass.config_entries.async_entries(DOMAIN)
            if e.state is ConfigEntryState.LOADED and (entry_id is None or e.entry_id == entry_id)
        ]
        if not entries:
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="no_loaded_entry")
        coordinator: TractivePlusCoordinator = entries[0].runtime_data
        path = call.data["path"]
        try:
            result = await coordinator.request(
                path, aps=call.data["aps"], max_bytes=MAX_PROBE_BINARY_BYTES
            )
        except TractivePlusError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="probe_failed",
                translation_placeholders={"path": path, "error": str(err)},
            ) from err
        if isinstance(result, bytes):
            if len(result) > MAX_PROBE_BINARY_BYTES:
                raise HomeAssistantError(
                    translation_domain=DOMAIN,
                    translation_key="probe_response_too_large",
                    translation_placeholders={"max_bytes": str(MAX_PROBE_BINARY_BYTES)},
                )
            # Réponse binaire (photo…) : encodée pour rester sérialisable.
            return {
                "result_base64": base64.b64encode(result).decode(),
                "size": len(result),
            }
        return {"result": result}

    async_register_admin_service(
        hass,
        DOMAIN,
        "probe",
        _probe,
        schema=PROBE_SCHEMA,
        supports_response=SupportsResponse.ONLY,
    )
    return True


async def async_setup_entry(hass: HomeAssistant, entry: TractivePlusConfigEntry) -> bool:
    """Configure Tractive Plus."""
    if CONF_EMAIL not in entry.data or CONF_PASSWORD not in entry.data:
        # Entree creee par une version < 0.3.0 (sans identifiants) :
        # Home Assistant propose alors de saisir les identifiants Tractive.
        raise ConfigEntryAuthFailed(
            translation_domain=DOMAIN, translation_key="credentials_required"
        )

    coordinator = TractivePlusCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_reload_entry))
    return True


async def _async_reload_entry(hass: HomeAssistant, entry: TractivePlusConfigEntry) -> None:
    """Recharge l'entree lors d'une modification des options."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_remove_config_entry_device(
    hass: HomeAssistant, entry: TractivePlusConfigEntry, device: dr.DeviceEntry
) -> bool:
    """Autorise la suppression d'un appareil dont le tracker a disparu du compte."""
    coordinator = entry.runtime_data
    return not any(
        identifier[0] == DOMAIN and identifier[1] in coordinator.tracker_ids()
        for identifier in device.identifiers
    )


async def async_unload_entry(hass: HomeAssistant, entry: TractivePlusConfigEntry) -> bool:
    """Decharge Tractive Plus."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
