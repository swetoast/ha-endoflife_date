"""Sensor platform for endoflife.date."""
from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import EndOfLifeConfigEntry
from .const import DOMAIN
from .coordinator import EndOfLifeCoordinator


async def async_setup_entry(
    hass: HomeAssistant,
    entry: EndOfLifeConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up endoflife.date sensors from a config entry."""
    async_add_entities([EndOfLifeDaysSensor(entry.runtime_data, entry)])


class EndOfLifeDaysSensor(CoordinatorEntity[EndOfLifeCoordinator], SensorEntity):
    """Sensor reporting days remaining until End of Life."""

    _attr_has_entity_name = True
    _attr_translation_key = "days_until_eol"
    _attr_native_unit_of_measurement = "d"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_icon = "mdi:calendar-clock"

    def __init__(
        self, coordinator: EndOfLifeCoordinator, entry: EndOfLifeConfigEntry
    ) -> None:
        super().__init__(coordinator)
        self._entry = entry
        self._attr_unique_id = f"{entry.entry_id}_days_until_eol"

    @property
    def device_info(self) -> DeviceInfo:
        """Group entities under a single service device."""
        return DeviceInfo(
            identifiers={(DOMAIN, self._entry.entry_id)},
            name=f"{self.coordinator.product} {self.coordinator.cycle}",
            manufacturer="endoflife.date",
            entry_type=DeviceEntryType.SERVICE,
            configuration_url=f"https://endoflife.date/{self.coordinator.product}",
        )

    @property
    def native_value(self) -> int | None:
        """Return days until EOL."""
        return self.coordinator.data.get("days_until_eol")

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return lifecycle metadata attributes."""
        data = self.coordinator.data
        return {
            "source": data.get("source"),
            "product": data.get("product"),
            "cycle": data.get("cycle"),
            "eol_date": data.get("eol_date"),
            "is_eol": data.get("is_eol"),
            "eoas_date": data.get("eoas_date"),
            "days_until_eoas": data.get("days_until_eoas"),
            "is_eoas": data.get("is_eoas"),
            "eoes_date": data.get("eoes_date"),
            "days_until_eoes": data.get("days_until_eoes"),
            "is_eoes": data.get("is_eoes"),
            "is_lts": data.get("is_lts"),
            "is_maintained": data.get("is_maintained"),
            "release_date": data.get("release_date"),
            "latest_version": data.get("latest_version"),
            "notes": data.get("notes"),
            "link": data.get("link"),
        }
