"""Coordinateur : sonde l'état des bots (aucun appel à l'API Decathlon payante)."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import PriceBotAuthError, PriceBotClient, PriceBotError
from .const import DOMAIN, UPDATE_INTERVAL

_LOGGER = logging.getLogger(__name__)


@dataclass
class PriceBotRuntime:
    client: PriceBotClient
    coordinator: "PriceBotCoordinator"


type PriceBotConfigEntry = ConfigEntry[PriceBotRuntime]


class PriceBotCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Lit /api/health et /api/decathlon toutes les 5 minutes.

    Ces deux routes lisent seulement les fichiers de config, la base SQLite et systemd :
    elles ne consomment aucun crédit api.sh.
    """

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, client: PriceBotClient) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=UPDATE_INTERVAL,
        )
        self.client = client

    async def _async_update_data(self) -> dict[str, Any]:
        try:
            health = await self.client.health()
            decathlon = await self.client.decathlon()
        except PriceBotAuthError as exc:
            raise UpdateFailed(f"{exc} Vérifie le jeton dans la configuration de l'intégration.") from exc
        except PriceBotError as exc:
            raise UpdateFailed(str(exc)) from exc
        return {"health": health, "decathlon": decathlon}
