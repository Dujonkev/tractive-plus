"""Fixtures Tractive Plus."""

from __future__ import annotations

from collections.abc import Generator
from typing import Any
from unittest.mock import patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.tractive_plus.api import (
    API_URL,
    APS_API_URL,
    TractivePlusError,
)
from custom_components.tractive_plus.const import DOMAIN

USER_ID = "user123"
TRACKER_ID = "TRK1"
PET_ID = "pet1"


def fake_responses() -> dict[str, Any]:
    """Reponses simulees de l'API Tractive."""
    return {
        f"user/{USER_ID}/trackable_objects": [{"_id": PET_ID}],
        f"trackable_object/{PET_ID}": {
            "_id": PET_ID,
            "device_id": TRACKER_ID,
            "details": {
                "name": "Rex",
                "activity_settings": {"daily_goal": 120, "daily_distance_goal": 3000},
            },
        },
        f"user/{USER_ID}/subscriptions": [{"_id": "sub_other"}, {"_id": "sub1"}],
        "subscription/sub_other": {"tracker_id": None, "status": "expired"},
        "subscription/sub1": {
            "tracker_id": TRACKER_ID,
            "status": "active",
            "valid_to": 1893456000,
            "insurance_active": True,
            "recurring": False,
        },
        f"tracker/{TRACKER_ID}": {"fw_version": "1.2.3", "hw_edition": "DOG6"},
        f"tracker/{TRACKER_ID}/geofences": [{"_id": "gf1"}],
        "geofence/gf1": {"name": "Jardin", "entered_at": 1700000000, "active": True},
        f"tracker/{TRACKER_ID}/power_saving_zones": [{"_id": "psz1"}],
        "power_saving_zone/psz1": {"name": "Maison"},
        f"device_hw_report/{TRACKER_ID}/": {
            "hw_status": "OK",
            "time": 1700000000,
            "battery_level": 82,
            "live_tracking": {"active": False},
            "led_control": {"active": False},
            "buzzer_control": {"active": False},
        },
        f"device_pos_report/{TRACKER_ID}": {
            "altitude": 12,
            "speed": 1.5,
            "course": 90,
            "latlong": [43.55, 6.96],
            "power_saving_zone_id": "psz1",
        },
        f"aps:pet/{PET_ID}/health/overview": {
            "content": {
                "activity": {"minutesActive": 60, "minutesGoal": 120},
                "sleep": {"minutesNightSleep": 400},
                "healthAlerts": {"unseenCount": 2},
            }
        },
    }


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: None) -> None:
    """Active les integrations personnalisees."""


@pytest.fixture
def responses() -> dict[str, Any]:
    """Reponses modifiables par test."""
    return fake_responses()


@pytest.fixture
def mock_api(responses: dict[str, Any]) -> Generator[dict[str, Any]]:
    """Remplace les appels reseau de TractivePlusApi."""

    async def _request(self, uri: str, aps: bool = False, *, max_bytes: int | None = None) -> Any:
        self._build_url(APS_API_URL if aps else API_URL, uri)  # validation
        key = f"aps:{uri}" if aps else uri
        if key not in responses:
            raise TractivePlusError(f"404 {uri}")
        return responses[key]

    async def _user_id(self) -> str:
        return USER_ID

    with (
        patch("custom_components.tractive_plus.api.TractivePlusApi.request", _request),
        patch("custom_components.tractive_plus.api.TractivePlusApi.user_id", _user_id),
    ):
        yield responses


@pytest.fixture
def config_entry() -> MockConfigEntry:
    """Entree de configuration."""
    return MockConfigEntry(
        domain=DOMAIN,
        title="kevin@example.com",
        unique_id=USER_ID,
        data={"email": "kevin@example.com", "password": "secret"},
    )
