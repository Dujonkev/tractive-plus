"""Config flow Tractive Plus."""

from __future__ import annotations

from collections.abc import Mapping
import logging
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.const import CONF_EMAIL, CONF_PASSWORD, CONF_SCAN_INTERVAL
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    BooleanSelector,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .api import TractivePlusApi, TractivePlusAuthError, TractivePlusError
from .const import (
    CONF_ENABLE_HEALTH,
    CONF_ENABLE_STANDALONE,
    CONF_SLOW_MULTIPLIER,
    DEFAULT_ENABLE_HEALTH,
    DEFAULT_ENABLE_STANDALONE,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_SLOW_MULTIPLIER,
    DOMAIN,
    MAX_SCAN_INTERVAL,
    MAX_SLOW_MULTIPLIER,
    MIN_SCAN_INTERVAL,
    MIN_SLOW_MULTIPLIER,
)

_LOGGER = logging.getLogger(__name__)

USER_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_EMAIL): TextSelector(TextSelectorConfig(type=TextSelectorType.EMAIL)),
        vol.Required(CONF_PASSWORD): TextSelector(
            TextSelectorConfig(type=TextSelectorType.PASSWORD)
        ),
    }
)


def _suggested_email(user_input: dict[str, Any] | None, fallback: str = "") -> dict[str, Any]:
    """Renvoie uniquement l'e-mail suggere (jamais le mot de passe)."""
    if user_input is not None:
        email = str(user_input.get(CONF_EMAIL, "")).strip()
        return {CONF_EMAIL: email} if email else {}
    return {CONF_EMAIL: fallback} if fallback else {}


class TractivePlusConfigFlow(ConfigFlow, domain=DOMAIN):
    """Flow de configuration : identifiants Tractive propres a Tractive Plus."""

    VERSION = 1

    @callback
    def _async_save_and_abort(
        self,
        entry: ConfigEntry,
        reason: str = "reconfigure_successful",
        *,
        data_updates: Mapping[str, Any] | None = None,
        **changes: Any,
    ) -> ConfigFlowResult:
        """Enregistre les réglages, recharge une seule fois et termine.

        L'écouteur de mise à jour recharge déjà l'intégration : on ne le fait nous-mêmes
        que s'il n'est pas là (entrée en erreur) ou si rien n'a changé.
        """
        if data_updates is not None:
            changes["data"] = {**entry.data, **data_updates}
        listening = bool(entry.update_listeners)
        changed = self.hass.config_entries.async_update_entry(entry, **changes)
        if not (changed and listening):
            self.hass.config_entries.async_schedule_reload(entry.entry_id)
        return self.async_abort(reason=reason)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> TractivePlusOptionsFlow:
        """Retourne le flux d'options Tractive Plus."""
        return TractivePlusOptionsFlow()

    async def _validate(self, email: str, password: str, errors: dict[str, str]) -> str | None:
        """Teste les identifiants et renvoie l'identifiant utilisateur Tractive."""
        api = TractivePlusApi(async_get_clientsession(self.hass), email, password)
        try:
            return await api.user_id()
        except TractivePlusAuthError:
            errors["base"] = "invalid_auth"
        except TractivePlusError:
            errors["base"] = "cannot_connect"
        except Exception:  # pylint: disable=broad-except
            _LOGGER.exception("Erreur inattendue pendant la connexion Tractive")
            errors["base"] = "unknown"
        return None

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Saisie des identifiants Tractive."""
        errors: dict[str, str] = {}
        if user_input is not None:
            email = user_input[CONF_EMAIL].strip()
            password = user_input[CONF_PASSWORD]
            user_id = await self._validate(email, password, errors)
            if user_id:
                await self.async_set_unique_id(user_id)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=email,
                    data={CONF_EMAIL: email, CONF_PASSWORD: password},
                )
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(
                USER_SCHEMA, _suggested_email(user_input)
            ),
            errors=errors,
        )

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        """Identifiants refuses (ou entree creee par une ancienne version)."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Redemande les identifiants Tractive."""
        errors: dict[str, str] = {}
        entry = self._get_reauth_entry()
        if user_input is not None:
            email = user_input[CONF_EMAIL].strip()
            password = user_input[CONF_PASSWORD]
            user_id = await self._validate(email, password, errors)
            if user_id:
                # Les entrees creees avant la 0.3.0 ont DOMAIN comme unique_id.
                if entry.unique_id not in (None, DOMAIN, user_id):
                    return self.async_abort(reason="unique_id_mismatch")
                return self._async_save_and_abort(
                    entry,
                    "reauth_successful",
                    unique_id=user_id,
                    title=email,
                    data={CONF_EMAIL: email, CONF_PASSWORD: password},
                )
        suggested = _suggested_email(user_input, entry.data.get(CONF_EMAIL, ""))
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=self.add_suggested_values_to_schema(USER_SCHEMA, suggested),
            errors=errors,
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Modifie l'e-mail ou le mot de passe sans supprimer l'integration."""
        errors: dict[str, str] = {}
        entry = self._get_reconfigure_entry()
        if user_input is not None:
            email = user_input[CONF_EMAIL].strip()
            password = user_input[CONF_PASSWORD]
            user_id = await self._validate(email, password, errors)
            if user_id:
                if entry.unique_id not in (None, DOMAIN, user_id):
                    return self.async_abort(reason="unique_id_mismatch")
                return self._async_save_and_abort(
                    entry,
                    unique_id=user_id,
                    title=email,
                    data={CONF_EMAIL: email, CONF_PASSWORD: password},
                )
        suggested = _suggested_email(user_input, entry.data.get(CONF_EMAIL, ""))
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(USER_SCHEMA, suggested),
            errors=errors,
        )


class TractivePlusOptionsFlow(OptionsFlow):
    """Flux d'options de Tractive Plus."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Configure l'intervalle d'interrogation et les fonctions optionnelles."""
        if user_input is not None:
            return self.async_create_entry(
                title="",
                data={
                    CONF_SCAN_INTERVAL: int(user_input[CONF_SCAN_INTERVAL]),
                    CONF_SLOW_MULTIPLIER: int(user_input[CONF_SLOW_MULTIPLIER]),
                    CONF_ENABLE_HEALTH: bool(user_input[CONF_ENABLE_HEALTH]),
                    CONF_ENABLE_STANDALONE: bool(user_input[CONF_ENABLE_STANDALONE]),
                },
            )

        options = self.config_entry.options
        schema = vol.Schema(
            {
                vol.Required(
                    CONF_SCAN_INTERVAL,
                    default=options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
                ): NumberSelector(
                    NumberSelectorConfig(
                        min=MIN_SCAN_INTERVAL,
                        max=MAX_SCAN_INTERVAL,
                        step=10,
                        mode=NumberSelectorMode.BOX,
                        unit_of_measurement="s",
                    )
                ),
                vol.Required(
                    CONF_SLOW_MULTIPLIER,
                    default=options.get(CONF_SLOW_MULTIPLIER, DEFAULT_SLOW_MULTIPLIER),
                ): NumberSelector(
                    NumberSelectorConfig(
                        min=MIN_SLOW_MULTIPLIER,
                        max=MAX_SLOW_MULTIPLIER,
                        step=1,
                        mode=NumberSelectorMode.BOX,
                    )
                ),
                vol.Required(
                    CONF_ENABLE_HEALTH,
                    default=options.get(CONF_ENABLE_HEALTH, DEFAULT_ENABLE_HEALTH),
                ): BooleanSelector(),
                vol.Required(
                    CONF_ENABLE_STANDALONE,
                    default=options.get(CONF_ENABLE_STANDALONE, DEFAULT_ENABLE_STANDALONE),
                ): BooleanSelector(),
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
