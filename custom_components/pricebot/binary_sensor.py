"""Capteurs binaires PriceBot : services en marche."""

from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import PriceBotConfigEntry
from .entity import PriceBotEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: PriceBotConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    async_add_entities([ServiceRunning(entry, "vinted"), ServiceRunning(entry, "decathlon")])


class ServiceRunning(PriceBotEntity, BinarySensorEntity):
    _attr_device_class = BinarySensorDeviceClass.RUNNING

    def __init__(self, entry: PriceBotConfigEntry, bot: str) -> None:
        super().__init__(entry, f"{bot}_running")
        self._bot = bot
        self._attr_translation_key = f"{bot}_running"

    @property
    def is_on(self) -> bool:
        return self.health.get(self._bot, {}).get("service", {}).get("active_state") == "active"

    @property
    def extra_state_attributes(self) -> dict:
        svc = self.health.get(self._bot, {}).get("service", {})
        return {"etat_systemd": svc.get("active_state"), "depuis": svc.get("since")}
