"""Diagnostics Tractive Plus (donnees personnelles masquees)."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_EMAIL, CONF_PASSWORD
from homeassistant.core import HomeAssistant

from . import TractivePlusConfigEntry

TO_REDACT = {
    CONF_EMAIL,
    CONF_PASSWORD,
    "access_token",
    "user_id",
    "unique_id",
    "title",
    # Positions et zones : revelent le domicile.
    "latlong",
    "latitude",
    "longitude",
    "coords",
    "coordinates",
    "address",
    "pos_uncertainty",
    # Donnees du compte et de l'animal.
    "name",
    "pet_name",
    "first_name",
    "last_name",
    "phone",
    "profile_picture_id",
    "cover_picture_id",
    "chip_id",
    "birthday",
    "owner_id",
    "payment_method",
}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: TractivePlusConfigEntry
) -> dict[str, Any]:
    """Diagnostics de l'entree de configuration."""
    coordinator = entry.runtime_data
    return {
        "entry": async_redact_data(entry.as_dict(), TO_REDACT),
        "last_update_success": coordinator.last_update_success,
        "update_interval": str(coordinator.update_interval),
        "data": async_redact_data(coordinator.data or {}, TO_REDACT),
    }
