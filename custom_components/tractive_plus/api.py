"""Client minimal pour l'API cloud Tractive, propre a Tractive Plus."""

from __future__ import annotations

import asyncio
from contextlib import nullcontext
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from http import HTTPStatus
import logging
import random
import time
from typing import Any

import aiohttp
from yarl import URL

_LOGGER = logging.getLogger(__name__)

API_URL = URL("https://graph.tractive.com/4/")
APS_API_URL = URL("https://aps-api.tractive.com/api/1/")
CLIENT_ID = "625e533dc3c3b41c28a669f0"
TIMEOUT = aiohttp.ClientTimeout(total=15)
TOKEN_REFRESH_MARGIN = 3600
MAX_RETRIES = 2
MAX_RETRY_AFTER = 60.0
VALID_COMMANDS = frozenset({"live_tracking", "buzzer_control", "led_control"})


class TractivePlusError(Exception):
    """Erreur generique de l'API Tractive."""


class TractivePlusAuthError(TractivePlusError):
    """Identifiants refuses ou jeton invalide."""


class TractivePlusApi:
    """Client Tractive base sur la session HTTP de Home Assistant."""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        email: str,
        password: str,
        semaphore: asyncio.Semaphore | None = None,
    ) -> None:
        """Initialise le client."""
        self._session = session
        self._email = email
        self._password = password
        self._credentials: dict[str, Any] | None = None
        self._lock = asyncio.Lock()
        self._semaphore = semaphore

    @staticmethod
    def _base_headers() -> dict[str, str]:
        return {
            "x-tractive-client": CLIENT_ID,
            "content-type": "application/json;charset=UTF-8",
            "accept": "application/json, text/plain, */*",
        }

    async def authenticate(self) -> dict[str, Any]:
        """Obtient (ou reutilise) un jeton d'acces."""
        async with self._lock:
            creds = self._credentials
            if creds and creds.get("expires_at", 0) - time.time() > TOKEN_REFRESH_MARGIN:
                return creds
            self._credentials = None
            try:
                async with self._session.post(
                    API_URL.join(URL("auth/token")),
                    json={
                        "platform_email": self._email,
                        "platform_token": self._password,
                        "grant_type": "tractive",
                    },
                    headers=self._base_headers(),
                    timeout=TIMEOUT,
                ) as resp:
                    if resp.status in (HTTPStatus.UNAUTHORIZED, HTTPStatus.FORBIDDEN):
                        raise TractivePlusAuthError("Identifiants Tractive refusés")
                    resp.raise_for_status()
                    creds = await resp.json(content_type=None)
            except TractivePlusError:
                raise
            except (aiohttp.ClientError, TimeoutError, ValueError) as err:
                raise TractivePlusError(
                    f"Authentification impossible : {str(err) or type(err).__name__}"
                ) from err
            if (
                not isinstance(creds, dict)
                or not isinstance(creds.get("access_token"), str)
                or not creds["access_token"]
                or not isinstance(creds.get("user_id"), (str, int))
                or not str(creds["user_id"])
            ):
                raise TractivePlusAuthError("Réponse d'authentification inattendue")
            self._credentials = creds
            return creds

    async def _invalidate_token(self, used_token: str) -> None:
        """Invalide le jeton en cache uniquement s'il n'a pas deja ete renouvele."""
        async with self._lock:
            if self._credentials and self._credentials.get("access_token") == used_token:
                self._credentials = None

    async def user_id(self) -> str:
        """Identifiant du compte Tractive."""
        return str((await self.authenticate())["user_id"])

    @staticmethod
    def _build_url(base: URL, uri: str) -> URL:
        """Construit l'URL d'un endpoint en restant sur l'hote Tractive.

        Un chemin absolu (``https://autre-site/...``, ``//hote/...``) ou
        contenant ``..`` ferait partir le jeton Bearer vers un autre serveur :
        on le refuse.
        """
        rel = URL(uri.strip())
        if rel.is_absolute() or rel.scheme or uri.lstrip().startswith("/"):
            raise TractivePlusError(f"Chemin d'endpoint invalide : {uri}")
        if ".." in rel.path.split("/"):
            raise TractivePlusError(f"Chemin d'endpoint invalide : {uri}")
        url = base.join(rel)
        if url.host != base.host or not url.path.startswith(base.path):
            raise TractivePlusError(f"Chemin d'endpoint invalide : {uri}")
        return url

    @staticmethod
    def _retry_after_delay(header: str | None, attempt: int) -> float:
        """Calcule le delai avant nouvel essai sur HTTP 429 (Retry-After + jitter borne)."""
        base: float | None = None
        if header:
            raw = header.strip()
            try:
                base = float(raw)
            except ValueError:
                try:
                    dt = parsedate_to_datetime(raw)
                    if dt.tzinfo is None:
                        dt = dt.replace(tzinfo=UTC)
                    base = (dt - datetime.now(UTC)).total_seconds()
                except (TypeError, ValueError, OverflowError):
                    base = None
        if base is None:
            base = 10.0 * attempt
        clamped = min(max(base, 1.0), MAX_RETRY_AFTER)
        return min(clamped + random.uniform(0.25, 1.75), MAX_RETRY_AFTER)

    @staticmethod
    async def _read_capped(resp: aiohttp.ClientResponse, max_bytes: int) -> bytes:
        """Lit une reponse binaire en plafonnant la taille maximale."""
        content = getattr(resp, "content", None)
        if content is not None and hasattr(content, "iter_chunked"):
            buf = bytearray()
            async for chunk in content.iter_chunked(65536):
                buf.extend(chunk)
                if len(buf) > max_bytes:
                    raise TractivePlusError(
                        f"Réponse binaire trop volumineuse (> {max_bytes} octets)"
                    )
            return bytes(buf)
        data = await resp.read()
        if len(data) > max_bytes:
            raise TractivePlusError(f"Réponse binaire trop volumineuse (> {max_bytes} octets)")
        return data

    async def request(self, uri: str, aps: bool = False, *, max_bytes: int | None = None) -> Any:
        """Requete GET authentifiee sur l'API Tractive."""
        url = self._build_url(APS_API_URL if aps else API_URL, uri)
        auth_retried = False
        rate_limit_retries = 0
        while True:
            creds = await self.authenticate()
            used_token = creds["access_token"]
            headers = {
                **self._base_headers(),
                "x-tractive-user": str(creds["user_id"]),
                "authorization": f"Bearer {used_token}",
            }
            retry_delay: float | None = None
            unauthorized = False
            try:
                async with self._semaphore if self._semaphore is not None else nullcontext():
                    async with self._session.get(url, headers=headers, timeout=TIMEOUT) as resp:
                        if resp.status == HTTPStatus.UNAUTHORIZED:
                            unauthorized = True
                        elif (
                            resp.status == HTTPStatus.TOO_MANY_REQUESTS
                            and rate_limit_retries < MAX_RETRIES
                        ):
                            rate_limit_retries += 1
                            retry_delay = self._retry_after_delay(
                                resp.headers.get("Retry-After"), rate_limit_retries
                            )
                        else:
                            resp.raise_for_status()
                            if max_bytes is not None:
                                content_length = resp.headers.get("Content-Length")
                                if content_length is not None:
                                    try:
                                        if int(content_length) > max_bytes:
                                            raise TractivePlusError(
                                                f"Réponse trop volumineuse ({content_length} > {max_bytes} octets)"
                                            )
                                    except ValueError:
                                        pass
                            if "application/json" in resp.headers.get("Content-Type", ""):
                                return await resp.json()
                            if max_bytes is not None:
                                return await self._read_capped(resp, max_bytes)
                            return await resp.read()
            except TractivePlusError:
                raise
            except (aiohttp.ClientError, TimeoutError, ValueError) as err:
                raise TractivePlusError(
                    f"Requête {uri} impossible : {str(err) or type(err).__name__}"
                ) from err

            if unauthorized:
                # Jeton expire cote serveur : on en redemande une seule fois.
                if auth_retried:
                    raise TractivePlusAuthError("Jeton Tractive refusé")
                await self._invalidate_token(used_token)
                auth_retried = True
                continue

            if retry_delay is not None:
                await asyncio.sleep(retry_delay)
                continue

    async def async_set_command(self, tracker_id: str, command: str, enabled: bool) -> Any:
        """Active ou desactive une commande du tracker."""
        if command not in VALID_COMMANDS:
            raise TractivePlusError(f"Commande Tractive inconnue : {command}")
        state = "on" if enabled else "off"
        return await self.request(f"tracker/{tracker_id}/command/{command}/{state}")
