"""Tests de mise en place, entites, diagnostics et probe."""

from __future__ import annotations

from typing import Any

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr, entity_registry as er

from custom_components.tractive_plus import async_remove_config_entry_device
from custom_components.tractive_plus.api import API_URL, TractivePlusApi, TractivePlusError
from custom_components.tractive_plus.const import DOMAIN
from custom_components.tractive_plus.diagnostics import (
    async_get_config_entry_diagnostics,
)

from .conftest import PET_ID, TRACKER_ID


async def _setup(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


def _state(hass: HomeAssistant, unique_id: str, platform: str = "sensor") -> Any:
    entity_id = er.async_get(hass).async_get_entity_id(platform, DOMAIN, unique_id)
    assert entity_id, unique_id
    return hass.states.get(entity_id)


async def test_setup_and_values(
    hass: HomeAssistant, mock_api: dict[str, Any], config_entry: MockConfigEntry
) -> None:
    """Les entites sont creees avec les bonnes valeurs."""
    await _setup(hass, config_entry)
    assert config_entry.state is ConfigEntryState.LOADED

    assert _state(hass, f"{TRACKER_ID}_plus_altitude").state == "12"
    assert _state(hass, f"{TRACKER_ID}_plus_course").attributes["unit_of_measurement"] == "°"
    assert _state(hass, f"{TRACKER_ID}_plus_zone_name").state == "Maison"
    # L'abonnement rattache au tracker est prefere a l'abonnement libre.
    assert _state(hass, f"{TRACKER_ID}_plus_subscription_status").state == "active"
    assert _state(hass, f"{PET_ID}_plus_activity_goal_progress").state == "50"
    assert _state(hass, f"{PET_ID}_plus_sleep_total").state == "400"
    assert _state(hass, f"{PET_ID}_plus_health_alerts").state == "2"

    geofence = _state(hass, f"{TRACKER_ID}_plus_geofence_gf1", "binary_sensor")
    assert geofence.state == "on"
    assert geofence.attributes["friendly_name"] == "Rex Zone Jardin"
    assert geofence.attributes["device_class"] == "presence"


async def test_missing_sleep_is_unknown(
    hass: HomeAssistant, mock_api: dict[str, Any], config_entry: MockConfigEntry
) -> None:
    """Sans donnees de sommeil, le capteur est inconnu (et non 0)."""
    mock_api[f"aps:pet/{PET_ID}/health/overview"] = {"content": {}}
    await _setup(hass, config_entry)
    assert _state(hass, f"{PET_ID}_plus_sleep_total").state == "unknown"


async def test_new_pet_and_removed_tracker(
    hass: HomeAssistant,
    mock_api: dict[str, Any],
    config_entry: MockConfigEntry,
) -> None:
    """Un nouvel animal cree ses entites ; un tracker disparu devient indisponible."""
    await _setup(hass, config_entry)
    coordinator = config_entry.runtime_data

    mock_api["user/user123/trackable_objects"] = [{"_id": "pet2"}]
    mock_api["trackable_object/pet2"] = {
        "_id": "pet2",
        "device_id": "TRK2",
        "details": {"name": "Mia"},
    }
    coordinator._cycle = 0  # force un cycle lent
    await coordinator.async_refresh()
    await hass.async_block_till_done()

    assert _state(hass, "TRK2_plus_altitude") is not None
    assert _state(hass, f"{TRACKER_ID}_plus_altitude").state == "unavailable"

    # L'ancien appareil peut etre supprime, pas le nouveau.
    device_registry = dr.async_get(hass)
    old = device_registry.async_get_device({(DOMAIN, TRACKER_ID)})
    new = device_registry.async_get_device({(DOMAIN, "TRK2")})
    assert await async_remove_config_entry_device(hass, config_entry, old)
    assert not await async_remove_config_entry_device(hass, config_entry, new)


async def test_diagnostics_redacted(
    hass: HomeAssistant, mock_api: dict[str, Any], config_entry: MockConfigEntry
) -> None:
    """Les diagnostics ne contiennent ni identifiants ni position."""
    await _setup(hass, config_entry)
    diag = await async_get_config_entry_diagnostics(hass, config_entry)
    text = str(diag)
    for secret in ("secret", "kevin@example.com", "43.55", "Rex", "Maison"):
        assert secret not in text
    assert diag["data"]["trackers"][TRACKER_ID]["pos"]["altitude"] == 12


async def test_probe_service(
    hass: HomeAssistant, mock_api: dict[str, Any], config_entry: MockConfigEntry
) -> None:
    """Le service probe renvoie la reponse et refuse les chemins hors Tractive."""
    await _setup(hass, config_entry)
    result = await hass.services.async_call(
        DOMAIN,
        "probe",
        {"path": f"tracker/{TRACKER_ID}"},
        blocking=True,
        return_response=True,
    )
    assert result["result"]["fw_version"] == "1.2.3"

    # Réponse binaire (photo) : renvoyée encodée en base64.
    mock_api["aps:pet/p1/photo"] = b"\x89PNG"
    result = await hass.services.async_call(
        DOMAIN,
        "probe",
        {"path": "pet/p1/photo", "aps": True},
        blocking=True,
        return_response=True,
    )
    assert result == {"result_base64": "iVBORw==", "size": 4}

    with pytest.raises(HomeAssistantError):
        await hass.services.async_call(
            DOMAIN,
            "probe",
            {"path": "https://evil.example.com/steal"},
            blocking=True,
            return_response=True,
        )


@pytest.mark.parametrize(
    "path",
    [
        "https://evil.example.com/x",
        "//evil.example.com/x",
        "/4/user",
        "../../other",
        "tracker/../../x",
    ],
)
def test_build_url_rejects(path: str) -> None:
    """Les chemins qui sortent de l'API Tractive sont refuses."""
    with pytest.raises(TractivePlusError):
        TractivePlusApi._build_url(API_URL, path)


def test_build_url_ok() -> None:
    """Un chemin relatif reste sur graph.tractive.com/4/."""
    url = TractivePlusApi._build_url(API_URL, "tracker/ABC?x=1")
    assert str(url) == "https://graph.tractive.com/4/tracker/ABC?x=1"


async def test_unload(
    hass: HomeAssistant, mock_api: dict[str, Any], config_entry: MockConfigEntry
) -> None:
    """L'entree se decharge proprement."""
    await _setup(hass, config_entry)
    assert await hass.config_entries.async_unload(config_entry.entry_id)
    assert config_entry.state is ConfigEntryState.NOT_LOADED


async def test_enum_states_are_normalized(
    hass: HomeAssistant, mock_api: dict[str, Any], config_entry: MockConfigEntry
) -> None:
    """Les états bruts de l'API deviennent des enums traduisibles (minuscules)."""
    mock_api[f"tracker/{TRACKER_ID}"] = {
        "fw_version": "1.2.3",
        "hw_edition": "DOG6",
        "battery_state": "REGULAR",
        "geofence_sensitivity": "HIGH",
        "battery_save_mode": False,
    }
    mock_api[f"device_pos_report/{TRACKER_ID}"]["sensor_used"] = "KNOWN_WIFI"
    mock_api[f"aps:pet/{PET_ID}/health/overview"]["content"]["scratch"] = {
        "status": "SOMETHING NEW"
    }
    await _setup(hass, config_entry)

    hw = _state(hass, f"{TRACKER_ID}_plus_hw_status")
    assert hw.state == "ok"
    assert hw.attributes["device_class"] == "enum"
    assert _state(hass, f"{TRACKER_ID}_plus_battery_state").state == "regular"
    assert _state(hass, f"{TRACKER_ID}_plus_geofence_sensitivity").state == "high"
    assert _state(hass, f"{TRACKER_ID}_plus_battery_save_mode").state == "off"
    assert _state(hass, f"{TRACKER_ID}_plus_sensor_used").state == "known_wifi"
    # Valeur inconnue : gardée (normalisée) et ajoutée aux options, sans erreur.
    scratch = _state(hass, f"{PET_ID}_plus_scratch_status")
    assert scratch.state == "something_new"
    assert "something_new" in scratch.attributes["options"]
