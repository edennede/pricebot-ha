"""Interrupteurs PriceBot : activer / arrêter chaque bot (comme les interrupteurs de l'admin)."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .api import PriceBotError
from .coordinator import PriceBotConfigEntry
from .entity import PriceBotEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: PriceBotConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    async_add_entities([VintedSwitch(entry), DecathlonSwitch(entry)])


class _BotSwitch(PriceBotEntity, SwitchEntity):
    async def _apply(self, on: bool) -> None:
        raise NotImplementedError

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._run(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._run(False)

    async def _run(self, on: bool) -> None:
        try:
            await self._apply(on)
        except PriceBotError as exc:
            raise HomeAssistantError(f"PriceBot : {exc}") from exc
        await self.coordinator.async_request_refresh()


class VintedSwitch(_BotSwitch):
    _attr_translation_key = "vinted"
    _attr_icon = "mdi:hanger"

    def __init__(self, entry: PriceBotConfigEntry) -> None:
        super().__init__(entry, "switch_vinted")

    @property
    def is_on(self) -> bool:
        return self.health.get("vinted", {}).get("service", {}).get("active_state") == "active"

    async def _apply(self, on: bool) -> None:
        await self.coordinator.client.set_vinted(on)


class DecathlonSwitch(_BotSwitch):
    _attr_translation_key = "decathlon"
    _attr_icon = "mdi:shoe-sneaker"

    def __init__(self, entry: PriceBotConfigEntry) -> None:
        super().__init__(entry, "switch_decathlon")

    @property
    def is_on(self) -> bool:
        return bool(self.health.get("decathlon", {}).get("enabled"))

    async def _apply(self, on: bool) -> None:
        await self.coordinator.client.set_decathlon(on)
