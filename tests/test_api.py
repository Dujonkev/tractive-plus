"""Tests du client HTTP Tractive (authentification, jeton, erreurs réseau)."""

from __future__ import annotations

from http import HTTPStatus
import time
from unittest.mock import patch

import aiohttp
import pytest
from yarl import URL
from pytest_homeassistant_custom_component.test_util.aiohttp import (
    AiohttpClientMocker,
    AiohttpClientMockResponse,
)

from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from custom_components.tractive_plus.api import (
    API_URL,
    APS_API_URL,
    TractivePlusApi,
    TractivePlusAuthError,
    TractivePlusError,
)

TOKEN_URL = str(API_URL.join(URL("auth/token")))
TRACKER_URL = str(API_URL) + "tracker/TRK1"
JSON = {"Content-Type": "application/json"}


def _token(access: str = "tok1", expires_in: int = 86400) -> dict:
    return {"user_id": "user123", "access_token": access, "expires_at": time.time() + expires_in}


def _api(hass: HomeAssistant) -> TractivePlusApi:
    return TractivePlusApi(async_get_clientsession(hass), "kevin@example.com", "secret")


async def test_authenticate_and_cache_token(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """Le jeton est demandé une seule fois tant qu'il est valide."""
    aioclient_mock.post(TOKEN_URL, json=_token())
    api = _api(hass)
    assert await api.user_id() == "user123"
    assert await api.user_id() == "user123"
    assert aioclient_mock.call_count == 1


async def test_token_renewed_when_close_to_expiry(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """Un jeton qui expire dans moins d'une heure est renouvelé."""
    aioclient_mock.post(TOKEN_URL, json=_token(expires_in=60))
    api = _api(hass)
    await api.authenticate()
    await api.authenticate()
    assert aioclient_mock.call_count == 2


@pytest.mark.parametrize("status", [HTTPStatus.UNAUTHORIZED, HTTPStatus.FORBIDDEN])
async def test_authenticate_rejected(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, status: HTTPStatus
) -> None:
    """Identifiants refusés -> erreur d'authentification."""
    aioclient_mock.post(TOKEN_URL, status=status)
    with pytest.raises(TractivePlusAuthError):
        await _api(hass).authenticate()


async def test_authenticate_unexpected_payload(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """Une réponse sans access_token est traitée comme un échec d'authentification."""
    aioclient_mock.post(TOKEN_URL, json={"oops": True})
    with pytest.raises(TractivePlusAuthError):
        await _api(hass).authenticate()


@pytest.mark.parametrize("exc", [aiohttp.ClientError(), TimeoutError()])
async def test_authenticate_network_error(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, exc: Exception
) -> None:
    """Erreur réseau à l'authentification -> erreur générique (pas de reauth)."""
    aioclient_mock.post(TOKEN_URL, exc=exc)
    with pytest.raises(TractivePlusError) as err:
        await _api(hass).authenticate()
    assert not isinstance(err.value, TractivePlusAuthError)


async def test_request_json_and_headers(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """Requête authentifiée : en-têtes corrects et JSON décodé."""
    aioclient_mock.post(TOKEN_URL, json=_token())
    aioclient_mock.get(TRACKER_URL, json={"fw_version": "1.2.3"}, headers=JSON)
    assert await _api(hass).request("tracker/TRK1") == {"fw_version": "1.2.3"}
    _, _, _, headers = aioclient_mock.mock_calls[-1]
    assert headers["authorization"] == "Bearer tok1"
    assert headers["x-tractive-user"] == "user123"


async def test_request_aps_binary(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """Les réponses non JSON sont renvoyées brutes, et aps=True vise l'autre API."""
    aioclient_mock.post(TOKEN_URL, json=_token())
    aioclient_mock.get(str(APS_API_URL) + "pet/p1/photo", content=b"\x89PNG")
    assert await _api(hass).request("pet/p1/photo", aps=True) == b"\x89PNG"


async def test_request_401_renews_token_once(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """Un 401 invalide le jeton, en redemande un, puis réessaie."""
    tokens = iter(["tok1", "tok2"])

    async def _token_response(method, url, data):
        return AiohttpClientMockResponse(method, url, json=_token(next(tokens)))

    aioclient_mock.post(TOKEN_URL, side_effect=_token_response)

    async def _tracker(method, url, data):
        # Le premier jeton est refusé par le serveur, le second accepté.
        auth = aioclient_mock.mock_calls[-1][3]["authorization"]
        if auth == "Bearer tok1":
            return AiohttpClientMockResponse(method, url, status=HTTPStatus.UNAUTHORIZED)
        return AiohttpClientMockResponse(method, url, json={"ok": True}, headers=JSON)

    aioclient_mock.get(TRACKER_URL, side_effect=_tracker)
    assert await _api(hass).request("tracker/TRK1") == {"ok": True}


async def test_request_401_everytime(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """Si le serveur refuse tous les jetons -> erreur d'authentification."""
    aioclient_mock.post(TOKEN_URL, json=_token())
    aioclient_mock.get(TRACKER_URL, status=HTTPStatus.UNAUTHORIZED)
    with pytest.raises(TractivePlusAuthError):
        await _api(hass).request("tracker/TRK1")


async def test_request_429_backoff_then_success(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """Un 429 déclenche une attente puis un nouvel essai."""
    statuses = iter([HTTPStatus.TOO_MANY_REQUESTS, HTTPStatus.OK])
    aioclient_mock.post(TOKEN_URL, json=_token())

    async def _tracker(method, url, data):
        return AiohttpClientMockResponse(
            method, url, status=next(statuses), json={"ok": True}, headers=JSON
        )

    aioclient_mock.get(TRACKER_URL, side_effect=_tracker)
    with patch("custom_components.tractive_plus.api.asyncio.sleep") as sleep:
        assert await _api(hass).request("tracker/TRK1") == {"ok": True}
    sleep.assert_awaited_once_with(10)


async def test_request_429_gives_up(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """Après plusieurs 429, on abandonne avec une erreur."""
    aioclient_mock.post(TOKEN_URL, json=_token())
    aioclient_mock.get(TRACKER_URL, status=HTTPStatus.TOO_MANY_REQUESTS)
    with (
        patch("custom_components.tractive_plus.api.asyncio.sleep"),
        pytest.raises(TractivePlusError),
    ):
        await _api(hass).request("tracker/TRK1")


async def test_request_network_error(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """Erreur réseau sur une requête -> TractivePlusError."""
    aioclient_mock.post(TOKEN_URL, json=_token())
    aioclient_mock.get(TRACKER_URL, exc=aiohttp.ClientError())
    with pytest.raises(TractivePlusError):
        await _api(hass).request("tracker/TRK1")
