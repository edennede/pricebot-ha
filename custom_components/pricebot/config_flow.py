"""Écran de configuration PriceBot (hôte, port, jeton machine)."""

from __future__ import annotations

import logging
import re
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .api import (
    PriceBotAuthError,
    PriceBotBlockedError,
    PriceBotClient,
    PriceBotConnectionError,
    PriceBotError,
)
from .const import CONF_TOKEN, DEFAULT_PORT, DOMAIN

_LOGGER = logging.getLogger(__name__)

_HOST_RE = re.compile(r"^(?:\d{1,3}(?:\.\d{1,3}){3}|[A-Za-z0-9](?:[A-Za-z0-9.-]{0,251}[A-Za-z0-9])?)$")


def _schema(defaults: dict[str, Any]) -> vol.Schema:
    return vol.Schema(
        {
            vol.Required(CONF_HOST, default=defaults.get(CONF_HOST, "")): TextSelector(),
            vol.Required(CONF_PORT, default=defaults.get(CONF_PORT, DEFAULT_PORT)): NumberSelector(
                NumberSelectorConfig(min=1, max=65535, step=1, mode=NumberSelectorMode.BOX)
            ),
            vol.Required(CONF_TOKEN): TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD)),
        }
    )


class PriceBotConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if self._async_current_entries():
            return self.async_abort(reason="single_instance_allowed")

        errors: dict[str, str] = {}
        if user_input is not None:
            host = str(user_input[CONF_HOST]).strip()
            port = int(user_input[CONF_PORT])
            token = str(user_input[CONF_TOKEN]).strip()
            if not _HOST_RE.match(host):
                errors[CONF_HOST] = "invalid_host"
            elif not token:
                errors[CONF_TOKEN] = "invalid_auth"
            else:
                client = PriceBotClient(async_get_clientsession(self.hass), host, port, token)
                try:
                    health = await client.health()
                except PriceBotAuthError:
                    errors["base"] = "invalid_auth"
                except PriceBotBlockedError:
                    errors["base"] = "blocked"
                except PriceBotConnectionError:
                    errors["base"] = "cannot_connect"
                except PriceBotError:
                    errors["base"] = "not_pricebot"
                except Exception:  # noqa: BLE001
                    _LOGGER.exception("Erreur inattendue pendant la validation PriceBot")
                    errors["base"] = "unknown"
                else:
                    if not isinstance(health, dict) or health.get("name") != "PriceBot":
                        errors["base"] = "not_pricebot"
                    else:
                        await self.async_set_unique_id(DOMAIN)
                        self._abort_if_unique_id_configured()
                        return self.async_create_entry(
                            title="PriceBot",
                            data={CONF_HOST: host, CONF_PORT: port, CONF_TOKEN: token},
                        )
            user_input = {CONF_HOST: host, CONF_PORT: port}

        return self.async_show_form(
            step_id="user",
            data_schema=_schema(user_input or {}),
            errors=errors,
        )
