"""Intégration PriceBot : bots Vinted / Decathlon / Telegram dans le menu latéral de Home Assistant."""

from __future__ import annotations

import logging
from pathlib import Path

from homeassistant.components import frontend, panel_custom
from homeassistant.components.http import StaticPathConfig
from homeassistant.const import CONF_HOST, CONF_PORT, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.typing import ConfigType

from .api import PriceBotClient
from .const import (
    CONF_TOKEN,
    DATA_SESSIONS,
    DATA_TARGET,
    DOMAIN,
    ICONSET_URL,
    PANEL_COMPONENT,
    PANEL_ICON,
    PANEL_STATIC_URL,
    PANEL_TITLE,
    PANEL_URL_PATH,
    UI_PREFIX,
    VERSION,
)
from .coordinator import PriceBotConfigEntry, PriceBotCoordinator, PriceBotRuntime
from .proxy import PriceBotSessionView, PriceBotUIView

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [Platform.SENSOR, Platform.BINARY_SENSOR, Platform.SWITCH, Platform.BUTTON]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Enregistre une seule fois les vues HTTP et les fichiers du panneau."""
    hass.data.setdefault(DOMAIN, {DATA_SESSIONS: {}, DATA_TARGET: None})
    hass.http.register_view(PriceBotSessionView(hass))
    hass.http.register_view(PriceBotUIView(hass))
    await hass.http.async_register_static_paths(
        [StaticPathConfig(PANEL_STATIC_URL, str(Path(__file__).parent / "frontend"), False)]
    )
    # Icône « pricebot:radar » du menu latéral (le numéro de version force le rechargement du cache)
    frontend.add_extra_js_url(hass, f"{ICONSET_URL}?v={VERSION}")
    return True


def _remove_panel(hass: HomeAssistant) -> None:
    if PANEL_URL_PATH in hass.data.get(frontend.DATA_PANELS, {}):
        frontend.async_remove_panel(hass, PANEL_URL_PATH)


async def async_setup_entry(hass: HomeAssistant, entry: PriceBotConfigEntry) -> bool:
    data = hass.data.setdefault(DOMAIN, {DATA_SESSIONS: {}, DATA_TARGET: None})

    client = PriceBotClient(
        async_get_clientsession(hass),
        entry.data[CONF_HOST],
        entry.data[CONF_PORT],
        entry.data[CONF_TOKEN],
    )
    coordinator = PriceBotCoordinator(hass, entry, client)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = PriceBotRuntime(client=client, coordinator=coordinator)

    data[DATA_TARGET] = {
        "host": entry.data[CONF_HOST],
        "port": entry.data[CONF_PORT],
        "token": entry.data[CONF_TOKEN],
    }

    _remove_panel(hass)
    await panel_custom.async_register_panel(
        hass,
        frontend_url_path=PANEL_URL_PATH,
        webcomponent_name=PANEL_COMPONENT,
        sidebar_title=PANEL_TITLE,
        sidebar_icon=PANEL_ICON,
        module_url=f"{PANEL_STATIC_URL}/pricebot-panel.js?v={VERSION}",
        embed_iframe=False,
        require_admin=True,
        config={"ui_base": UI_PREFIX + "/", "version": VERSION},
    )

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: PriceBotConfigEntry) -> bool:
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        _remove_panel(hass)
        data = hass.data.get(DOMAIN, {})
        data[DATA_TARGET] = None
        data.get(DATA_SESSIONS, {}).clear()
    return unloaded
