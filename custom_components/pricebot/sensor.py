"""Capteurs PriceBot : quota API Decathlon et prix par variante."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import PriceBotConfigEntry
from .entity import PriceBotEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: PriceBotConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator = entry.runtime_data.coordinator
    async_add_entities([QuotaMonthSensor(entry), QuotaDaySensor(entry)])

    known: set[str] = set()

    @callback
    def _add_new_variants() -> None:
        new = []
        for item in (coordinator.data or {}).get("decathlon", {}).get("items", []):
            for var in item.get("variants", []):
                key = f"{var.get('model_id')}_{var.get('size')}"
                if key not in known:
                    known.add(key)
                    new.append(VariantPriceSensor(entry, item, var))
        if new:
            async_add_entities(new)

    _add_new_variants()
    entry.async_on_unload(coordinator.async_add_listener(_add_new_variants))


class QuotaMonthSensor(PriceBotEntity, SensorEntity):
    _attr_translation_key = "quota_month"
    _attr_icon = "mdi:counter"
    _attr_native_unit_of_measurement = "crédits"
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, entry: PriceBotConfigEntry) -> None:
        super().__init__(entry, "quota_month")

    @property
    def _quota(self) -> dict:
        return self.health.get("decathlon", {}).get("quota", {})

    @property
    def native_value(self) -> int | None:
        return self._quota.get("used")

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        q = self._quota
        return {"mois": q.get("month"), "limite": q.get("limit"), "blocage_a": q.get("block_at")}


class QuotaDaySensor(PriceBotEntity, SensorEntity):
    _attr_translation_key = "quota_day"
    _attr_icon = "mdi:calendar-today"
    _attr_native_unit_of_measurement = "crédits"
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, entry: PriceBotConfigEntry) -> None:
        super().__init__(entry, "quota_day")

    @property
    def _quota(self) -> dict:
        return self.health.get("decathlon", {}).get("quota", {})

    @property
    def native_value(self) -> int | None:
        return self._quota.get("day_used")

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        q = self._quota
        return {"jour": q.get("day"), "limite_jour": q.get("day_limit")}


class VariantPriceSensor(PriceBotEntity, SensorEntity):
    _attr_icon = "mdi:tag"
    _attr_native_unit_of_measurement = "EUR"
    _attr_suggested_display_precision = 2
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, entry: PriceBotConfigEntry, item: dict, var: dict) -> None:
        self._model_id = str(var.get("model_id"))
        self._size = str(var.get("size"))
        super().__init__(entry, f"price_{self._model_id}_{self._size}")
        color = var.get("color") or self._model_id
        self._attr_name = f"Prix {item.get('name', '')} {color} T{self._size}".strip()

    def _find(self) -> tuple[dict | None, dict | None]:
        for item in self.decathlon.get("items", []):
            for var in item.get("variants", []):
                if str(var.get("model_id")) == self._model_id and str(var.get("size")) == self._size:
                    return item, var
        return None, None

    @property
    def available(self) -> bool:
        return super().available and self._find()[1] is not None

    @property
    def native_value(self) -> float | None:
        _, var = self._find()
        latest = (var or {}).get("latest") or {}
        return latest.get("price")

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        item, var = self._find()
        if not var:
            return {}
        latest = var.get("latest") or {}
        return {
            "article": item.get("name") if item else None,
            "seuil": var.get("target_price"),
            "stock": latest.get("stock"),
            "releve_utc": latest.get("checked_at"),
            "article_actif": item.get("enabled") if item else None,
            "prochain_controle": item.get("next_check") if item else None,
        }
