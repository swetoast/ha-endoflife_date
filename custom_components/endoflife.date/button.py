"""Button platform for endoflife.date."""
from __future__ import annotations

from homeassistant.components.button import ButtonEntity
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
    """Set up endoflife.date button entities from a config entry."""
    async_add_entities([EndOfLifeRefreshButton(entry.runtime_data, entry)])


class EndOfLifeRefreshButton(CoordinatorEntity[EndOfLifeCoordinator], ButtonEntity):
    """Button to trigger an immediate refresh from endoflife.date."""

    _attr_has_entity_name = True
    _attr_translation_key = "refresh_now"
    _attr_icon = "mdi:refresh"

    def __init__(
        self, coordinator: EndOfLifeCoordinator, entry: EndOfLifeConfigEntry
    ) -> None:
        super().__init__(coordinator)
        self._entry = entry
        self._attr_unique_id = f"{entry.entry_id}_refresh_now"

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

    async def async_press(self) -> None:
        """Force an immediate coordinator refresh."""
        await self.coordinator.async_request_refresh()
