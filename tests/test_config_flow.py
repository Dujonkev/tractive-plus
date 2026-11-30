"""Tests du config flow."""

from __future__ import annotations

from unittest.mock import patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from custom_components.tractive_plus.api import TractivePlusAuthError, TractivePlusError
from custom_components.tractive_plus.const import DOMAIN

USER_ID_PATH = "custom_components.tractive_plus.config_flow.TractivePlusApi.user_id"
SETUP_PATH = "custom_components.tractive_plus.async_setup_entry"
INPUT = {"email": "kevin@example.com", "password": "secret"}


async def test_user_flow(hass: HomeAssistant) -> None:
    """Creation d'une entree."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    with patch(USER_ID_PATH, return_value="user123"), patch(SETUP_PATH, return_value=True):
        result = await hass.config_entries.flow.async_configure(result["flow_id"], INPUT)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["result"].unique_id == "user123"


@pytest.mark.parametrize(
    ("error", "key"),
    [
        (TractivePlusAuthError("x"), "invalid_auth"),
        (TractivePlusError("x"), "cannot_connect"),
        (RuntimeError("x"), "unknown"),
    ],
)
async def test_user_flow_errors(hass: HomeAssistant, error: Exception, key: str) -> None:
    """Les erreurs sont affichees sur le formulaire."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    with patch(USER_ID_PATH, side_effect=error):
        result = await hass.config_entries.flow.async_configure(result["flow_id"], INPUT)
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": key}


async def test_already_configured(hass: HomeAssistant) -> None:
    """Le meme compte ne peut pas etre ajoute deux fois."""
    MockConfigEntry(domain=DOMAIN, unique_id="user123", data=INPUT).add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    with patch(USER_ID_PATH, return_value="user123"):
        result = await hass.config_entries.flow.async_configure(result["flow_id"], INPUT)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_reauth_wrong_account(hass: HomeAssistant) -> None:
    """La reauthentification refuse un autre compte Tractive."""
    entry = MockConfigEntry(domain=DOMAIN, unique_id="user123", data=INPUT)
    entry.add_to_hass(hass)
    result = await entry.start_reauth_flow(hass)
    with patch(USER_ID_PATH, return_value="other"):
        result = await hass.config_entries.flow.async_configure(result["flow_id"], INPUT)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "unique_id_mismatch"


async def test_reconfigure(hass: HomeAssistant) -> None:
    """La reconfiguration met à jour les identifiants du même compte."""
    entry = MockConfigEntry(domain=DOMAIN, unique_id="user123", data=INPUT)
    entry.add_to_hass(hass)
    result = await entry.start_reconfigure_flow(hass)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "reconfigure"
    new_input = {"email": "kevin+new@example.com", "password": "nouveau"}
    with patch(USER_ID_PATH, return_value="user123"), patch(SETUP_PATH, return_value=True):
        result = await hass.config_entries.flow.async_configure(result["flow_id"], new_input)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert entry.data == new_input
    assert entry.title == "kevin+new@example.com"


async def test_reconfigure_wrong_account(hass: HomeAssistant) -> None:
    """La reconfiguration refuse de basculer sur un autre compte Tractive."""
    entry = MockConfigEntry(domain=DOMAIN, unique_id="user123", data=INPUT)
    entry.add_to_hass(hass)
    result = await entry.start_reconfigure_flow(hass)
    with patch(USER_ID_PATH, return_value="other"):
        result = await hass.config_entries.flow.async_configure(result["flow_id"], INPUT)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "unique_id_mismatch"


async def test_reconfigure_invalid_auth(hass: HomeAssistant) -> None:
    """Mot de passe refusé : le formulaire est réaffiché avec l'erreur."""
    entry = MockConfigEntry(domain=DOMAIN, unique_id="user123", data=INPUT)
    entry.add_to_hass(hass)
    result = await entry.start_reconfigure_flow(hass)
    with patch(USER_ID_PATH, side_effect=TractivePlusAuthError):
        result = await hass.config_entries.flow.async_configure(result["flow_id"], INPUT)
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_auth"}
