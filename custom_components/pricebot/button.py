"""Bouton PriceBot « Vérifier maintenant » (Decathlon).

Consomme 1 crédit api.sh par article actif : désactivé par défaut, à activer volontairement.
"""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .api import PriceBotError
from .coordinator import PriceBotConfigEntry
from .entity import PriceBotEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: PriceBotConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    async_add_entities([CheckNowButton(entry)])


class CheckNowButton(PriceBotEntity, ButtonEntity):
    _attr_translation_key = "check_now"
    _attr_icon = "mdi:cash-sync"
    _attr_entity_registry_enabled_default = False

    def __init__(self, entry: PriceBotConfigEntry) -> None:
        super().__init__(entry, "check_now")

    async def async_press(self) -> None:
        try:
            await self.coordinator.client.decathlon_check_now()
        except PriceBotError as exc:
            raise HomeAssistantError(f"PriceBot : {exc}") from exc
        await self.coordinator.async_request_refresh()
