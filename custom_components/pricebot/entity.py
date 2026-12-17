"""Entité de base PriceBot (un appareil « PriceBot »)."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, PANEL_URL_PATH, VERSION
from .coordinator import PriceBotConfigEntry, PriceBotCoordinator


class PriceBotEntity(CoordinatorEntity[PriceBotCoordinator]):
    _attr_has_entity_name = True

    def __init__(self, entry: PriceBotConfigEntry, key: str) -> None:
        super().__init__(entry.runtime_data.coordinator)
        self._entry = entry
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        health = (self.coordinator.data or {}).get("health", {})
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name="PriceBot",
            manufacturer="PriceBot",
            model="Bots Vinted / Decathlon",
            sw_version=str(health.get("version") or VERSION),
            entry_type=DeviceEntryType.SERVICE,
            configuration_url=f"homeassistant://{PANEL_URL_PATH}",
        )

    @property
    def health(self) -> dict:
        return (self.coordinator.data or {}).get("health", {})

    @property
    def decathlon(self) -> dict:
        return (self.coordinator.data or {}).get("decathlon", {})
