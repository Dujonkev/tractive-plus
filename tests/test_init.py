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
from custom_components.tractive_plus.api import (
    API_URL,
    TractivePlusApi,
    TractivePlusError,
)
from custom_components.tractive_plus.const import (
    CONF_ENABLE_HEALTH,
    CONF_ENABLE_STANDALONE,
    DOMAIN,
    MAX_PROBE_BINARY_BYTES,
)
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
    mock_api["device_pos_report/TRK2"] = {"altitude": 5}
    coordinator._cycle = 0  # force un cycle lent
    await coordinator.async_refresh()
    await hass.async_block_till_done()

    assert _state(hass, "TRK2_plus_altitude") is not None
    assert _state(hass, f"{TRACKER_ID}_plus_altitude").state == "unavailable"
    # Le cache de l'ancien tracker a ete purge.
    assert not any(key.endswith(f"_{TRACKER_ID}") for key in coordinator._cache)

    # L'ancien appareil peut etre supprime, pas le nouveau.
    device_registry = dr.async_get(hass)
    devices = dr.async_entries_for_config_entry(device_registry, config_entry.entry_id)
    old = next(d for d in devices if (DOMAIN, TRACKER_ID) in d.identifiers)
    new = next(d for d in devices if (DOMAIN, "TRK2") in d.identifiers)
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


async def test_position_accuracy_zero_preserved(
    hass: HomeAssistant, mock_api: dict[str, Any], config_entry: MockConfigEntry
) -> None:
    """Une precision de 0 m est conservee et ne devient pas unknown."""
    mock_api[f"device_pos_report/{TRACKER_ID}"]["pos_uncertainty"] = 0
    await _setup(hass, config_entry)
    assert _state(hass, f"{TRACKER_ID}_plus_position_accuracy").state == "0"


async def test_duration_device_class_and_new_sensors(
    hass: HomeAssistant, mock_api: dict[str, Any], config_entry: MockConfigEntry
) -> None:
    """Les nouveaux capteurs sante/abonnement et le device_class DURATION fonctionnent."""
    mock_api[f"tracker/{TRACKER_ID}"]["battery_save_mode"] = True
    mock_api[f"aps:pet/{PET_ID}/health/overview"] = {
        "content": {
            "activity": {
                "minutesActive": 75,
                "minutesGoal": 120,
                "hourlyDistribution": [5] * 24,
            },
            "sleep": {
                "minutesDaySleep": 90,
                "minutesNightSleep": 410,
                "disturbances": 3,
            },
            "healthAlerts": {"unseenCount": 1},
        }
    }
    await _setup(hass, config_entry)

    sleep_total = _state(hass, f"{PET_ID}_plus_sleep_total")
    assert sleep_total.state == "500"
    assert sleep_total.attributes["device_class"] == "duration"

    sleep_day = _state(hass, f"{PET_ID}_plus_sleep_day")
    assert sleep_day.state == "90"
    assert sleep_day.attributes["device_class"] == "duration"

    sleep_night = _state(hass, f"{PET_ID}_plus_sleep_night")
    assert sleep_night.state == "410"
    assert sleep_night.attributes["device_class"] == "duration"

    assert _state(hass, f"{PET_ID}_plus_sleep_disturbances").state == "3"

    active = _state(hass, f"{PET_ID}_plus_activity_active_minutes")
    assert active.state == "75"
    assert active.attributes["device_class"] == "duration"

    goal = _state(hass, f"{PET_ID}_plus_activity_goal_minutes")
    assert goal.state == "120"
    assert goal.attributes["device_class"] == "duration"

    cur_hour = _state(hass, f"{PET_ID}_plus_activity_current_hour")
    assert cur_hour.attributes["device_class"] == "duration"

    days_rem = _state(hass, f"{TRACKER_ID}_plus_subscription_days_remaining")
    assert int(days_rem.state) >= 0
    assert days_rem.attributes["device_class"] == "duration"

    bsm = _state(hass, f"{TRACKER_ID}_plus_battery_save_mode", "binary_sensor")
    assert bsm.state == "on"


async def test_slow_cache_not_poisoned_on_transient_error(
    hass: HomeAssistant, mock_api: dict[str, Any], config_entry: MockConfigEntry
) -> None:
    """Une erreur transitoire en cycle lent conserve le cache precedent."""
    await _setup(hass, config_entry)
    coordinator = config_entry.runtime_data
    assert _state(hass, f"{TRACKER_ID}_plus_fw_version").state == "1.2.3"

    # Simule une panne temporaire sur les endpoints lents.
    del mock_api[f"tracker/{TRACKER_ID}"]
    del mock_api["user/user123/subscriptions"]
    coordinator._cycle = 0
    await coordinator.async_refresh()
    await hass.async_block_till_done()

    assert _state(hass, f"{TRACKER_ID}_plus_fw_version").state == "1.2.3"
    assert _state(hass, f"{TRACKER_ID}_plus_subscription_status").state == "active"


async def test_all_fast_endpoints_fail_raises_update_failed(
    hass: HomeAssistant, mock_api: dict[str, Any], config_entry: MockConfigEntry
) -> None:
    """Si tous les endpoints rapides echouent, la mise a jour echoue sans effacer les donnees."""
    await _setup(hass, config_entry)
    coordinator = config_entry.runtime_data
    cycle_before = coordinator._cycle

    del mock_api[f"device_hw_report/{TRACKER_ID}/"]
    del mock_api[f"device_pos_report/{TRACKER_ID}"]
    del mock_api[f"aps:pet/{PET_ID}/health/overview"]

    await coordinator.async_refresh()
    await hass.async_block_till_done()

    assert coordinator.last_update_success is False
    # _cycle ne doit pas etre incremente quand la mise a jour echoue.
    assert coordinator._cycle == cycle_before


async def test_geofence_renamed_and_deleted(
    hass: HomeAssistant, mock_api: dict[str, Any], config_entry: MockConfigEntry
) -> None:
    """Une cloture renommee met a jour son nom ; une cloture supprimee est retiree du registre."""
    await _setup(hass, config_entry)
    coordinator = config_entry.runtime_data
    ent_reg = er.async_get(hass)
    uid = f"{TRACKER_ID}_plus_geofence_gf1"
    entity_id = ent_reg.async_get_entity_id("binary_sensor", DOMAIN, uid)
    assert entity_id is not None

    # Renommage de la cloture.
    mock_api["geofence/gf1"]["name"] = "Grand Jardin"
    await coordinator.async_refresh()
    await hass.async_block_till_done()

    state = hass.states.get(entity_id)
    assert state.attributes["name"] == "Grand Jardin"
    assert "Grand Jardin" in state.attributes["friendly_name"]

    # Panne transitoire sur geofence/gf1 : ne supprime PAS l'entite du registre.
    saved_gf = mock_api.pop("geofence/gf1")
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    assert ent_reg.async_get_entity_id("binary_sensor", DOMAIN, uid) == entity_id

    # Suppression reelle de la cloture (liste valide vide en cycle lent).
    mock_api["geofence/gf1"] = saved_gf
    mock_api[f"tracker/{TRACKER_ID}/geofences"] = []
    coordinator._cycle = 0
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    assert ent_reg.async_get_entity_id("binary_sensor", DOMAIN, uid) is None


async def test_diagnostics_redacts_extended_pii(
    hass: HomeAssistant, mock_api: dict[str, Any], config_entry: MockConfigEntry
) -> None:
    """Les diagnostics masquent Wi-Fi, MAC, IMEI, facturation et geometrie des zones."""
    mock_api["power_saving_zone/psz1"] = {
        "name": "Maison",
        "ssid": "Livebox-Secret",
        "wifi_ssid": "MyWifi",
        "bssid": "AA:BB:CC:DD:EE:FF",
        "mac_address": "11:22:33:44:55:66",
    }
    mock_api[f"tracker/{TRACKER_ID}"].update(
        {"imei": "123456789012345", "iccid": "8933100000000000", "hw_id": "HW999"}
    )
    mock_api["geofence/gf1"].update({"center": [43.55, 6.96], "vertices": [[43.55, 6.96]]})
    mock_api["subscription/sub1"].update(
        {
            "billing_email": "bill@example.com",
            "street": "10 Rue Secrete",
            "city": "Nice",
            "transaction_id": "TXN-42",
        }
    )
    await _setup(hass, config_entry)
    diag = await async_get_config_entry_diagnostics(hass, config_entry)
    text = str(diag)
    for secret in (
        "Livebox-Secret",
        "MyWifi",
        "AA:BB:CC:DD:EE:FF",
        "11:22:33:44:55:66",
        "123456789012345",
        "8933100000000000",
        "HW999",
        "bill@example.com",
        "10 Rue Secrete",
        "Nice",
        "TXN-42",
    ):
        assert secret not in text


async def test_probe_rejects_oversized_binary(
    hass: HomeAssistant, mock_api: dict[str, Any], config_entry: MockConfigEntry
) -> None:
    """Le service probe rejette les reponses binaires depassant la limite."""
    await _setup(hass, config_entry)
    mock_api["aps:pet/p1/huge"] = b"\x00" * (MAX_PROBE_BINARY_BYTES + 1)
    with pytest.raises(HomeAssistantError):
        await hass.services.async_call(
            DOMAIN,
            "probe",
            {"path": "pet/p1/huge", "aps": True},
            blocking=True,
            return_response=True,
        )


async def test_switches_control_tracker(
    hass: HomeAssistant, mock_api: dict[str, Any], config_entry: MockConfigEntry
) -> None:
    """Les interrupteurs live_tracking, led_control et buzzer_control pilotent le tracker."""
    mock_api[f"tracker/{TRACKER_ID}/command/led_control/on"] = {"pending": True}
    mock_api[f"tracker/{TRACKER_ID}/command/led_control/off"] = {"pending": True}
    await _setup(hass, config_entry)

    led_uid = f"{TRACKER_ID}_plus_led_control"
    led_id = er.async_get(hass).async_get_entity_id("switch", DOMAIN, led_uid)
    assert led_id is not None
    assert hass.states.get(led_id).state == "off"

    mock_api[f"device_hw_report/{TRACKER_ID}/"]["led_control"] = {"active": True}
    await hass.services.async_call("switch", "turn_on", {"entity_id": led_id}, blocking=True)
    await hass.async_block_till_done()
    assert hass.states.get(led_id).state == "on"

    # Commande en erreur -> HomeAssistantError.
    buzzer_id = er.async_get(hass).async_get_entity_id(
        "switch", DOMAIN, f"{TRACKER_ID}_plus_buzzer_control"
    )
    with pytest.raises(HomeAssistantError):
        await hass.services.async_call("switch", "turn_on", {"entity_id": buzzer_id}, blocking=True)


async def test_pet_photo_image_entity(
    hass: HomeAssistant, mock_api: dict[str, Any], config_entry: MockConfigEntry
) -> None:
    """L'entite image telecharge et met en cache la photo de l'animal (ou None sans photo)."""
    mock_api[f"trackable_object/{PET_ID}"]["details"]["profile_picture_id"] = "pic42"
    mock_api["media/resource/pic42"] = b"\x89PNG\r\n\x1a\nfake"
    await _setup(hass, config_entry)

    entity_id = er.async_get(hass).async_get_entity_id("image", DOMAIN, f"{PET_ID}_plus_pet_photo")
    assert entity_id is not None

    from homeassistant.components.image import async_get_image

    img = await async_get_image(hass, entity_id)
    assert img.content == b"\x89PNG\r\n\x1a\nfake"
    assert img.content_type == "image/png"


async def test_standalone_entities_opt_in(hass: HomeAssistant, mock_api: dict[str, Any]) -> None:
    """Le device_tracker GPS et le capteur batterie % ne sont crees que si l'option est activee."""
    entry_default = MockConfigEntry(
        domain=DOMAIN,
        title="kevin@example.com",
        unique_id="user123",
        data={"email": "kevin@example.com", "password": "secret"},
    )
    await _setup(hass, entry_default)
    ent_reg = er.async_get(hass)
    assert (
        ent_reg.async_get_entity_id("device_tracker", DOMAIN, f"{TRACKER_ID}_plus_tracker") is None
    )
    assert ent_reg.async_get_entity_id("sensor", DOMAIN, f"{TRACKER_ID}_plus_battery_level") is None
    await hass.config_entries.async_unload(entry_default.entry_id)

    entry_standalone = MockConfigEntry(
        domain=DOMAIN,
        title="kevin@example.com",
        unique_id="user123_standalone",
        data={"email": "kevin@example.com", "password": "secret"},
        options={CONF_ENABLE_STANDALONE: True},
    )
    await _setup(hass, entry_standalone)
    dt_state = _state(hass, f"{TRACKER_ID}_plus_tracker", "device_tracker")
    assert dt_state.attributes["latitude"] == 43.55
    assert dt_state.attributes["longitude"] == 6.96
    assert dt_state.attributes["battery_level"] == 82
    assert _state(hass, f"{TRACKER_ID}_plus_battery_level").state == "82"


async def test_geofence_event_entity(
    hass: HomeAssistant, mock_api: dict[str, Any], config_entry: MockConfigEntry
) -> None:
    """L'entite event emet exited puis entered avec le nom de la cloture."""
    await _setup(hass, config_entry)
    coordinator = config_entry.runtime_data
    event_id = er.async_get(hass).async_get_entity_id(
        "event", DOMAIN, f"{TRACKER_ID}_plus_geofence_event"
    )
    assert event_id is not None

    # Sortie de la cloture Jardin.
    mock_api["geofence/gf1"]["entered_at"] = None
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    ev = hass.states.get(event_id)
    assert ev.attributes["event_type"] == "exited"
    assert ev.attributes["geofence_name"] == "Jardin"

    # Retour dans la cloture Jardin.
    mock_api["geofence/gf1"]["entered_at"] = 1700001000
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    ev = hass.states.get(event_id)
    assert ev.attributes["event_type"] == "entered"
    assert ev.attributes["geofence_name"] == "Jardin"


async def test_disable_health_option_skips_aps(
    hass: HomeAssistant, mock_api: dict[str, Any]
) -> None:
    """Quand enable_health est False, l'endpoint APS sante n'est pas interroge."""
    del mock_api[f"aps:pet/{PET_ID}/health/overview"]
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="kevin@example.com",
        unique_id="user123_nohealth",
        data={"email": "kevin@example.com", "password": "secret"},
        options={CONF_ENABLE_HEALTH: False},
    )
    await _setup(hass, entry)
    assert entry.state is ConfigEntryState.LOADED
    assert _state(hass, f"{PET_ID}_plus_sleep_total").state == "unknown"


async def test_home_distance(
    hass: HomeAssistant, mock_api: dict[str, Any], config_entry: MockConfigEntry
) -> None:
    """Distance et direction depuis la position de Home Assistant."""
    await _setup(hass, config_entry)
    latitude, longitude = config_entry.runtime_data.data["trackers"][TRACKER_ID]["pos"]["latlong"]
    # Maison placee 0,01 degre (environ 1,1 km) au sud de l'animal.
    hass.config.latitude, hass.config.longitude = latitude - 0.01, longitude
    config_entry.runtime_data.async_update_listeners()
    await hass.async_block_till_done()
    state = _state(hass, f"{TRACKER_ID}_plus_home_distance")
    assert 1080 < float(state.state) < 1140
    assert state.attributes["direction"] == "n"
