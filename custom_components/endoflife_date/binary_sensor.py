"""Binary sensor platform for endoflife.date."""
from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import EndOfLifeConfigEntry
from .const import CONF_WARNING_DAYS, DEFAULT_WARNING_DAYS, DOMAIN
from .coordinator import EndOfLifeCoordinator


async def async_setup_entry(
    hass: HomeAssistant,
    entry: EndOfLifeConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up endoflife.date binary sensors from a config entry."""
    warning_days = entry.options.get(
        CONF_WARNING_DAYS,
        entry.data.get(CONF_WARNING_DAYS, DEFAULT_WARNING_DAYS),
    )
    async_add_entities(
        [EndOfLifeAlertBinarySensor(entry.runtime_data, entry, warning_days)]
    )


class EndOfLifeAlertBinarySensor(
    CoordinatorEntity[EndOfLifeCoordinator], BinarySensorEntity
):
    """Binary sensor that turns on when EOL is reached or within warning days."""

    _attr_has_entity_name = True
    _attr_translation_key = "eol_alert"
    _attr_device_class = BinarySensorDeviceClass.PROBLEM

    def __init__(
        self,
        coordinator: EndOfLifeCoordinator,
        entry: EndOfLifeConfigEntry,
        warning_days: int,
    ) -> None:
        super().__init__(coordinator)
        self._entry = entry
        self._warning_days = warning_days
        self._attr_unique_id = f"{entry.entry_id}_eol_alert"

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
    def is_on(self) -> bool:
        """Return true if product cycle is EOL or within warning window."""
        data = self.coordinator.data
        if data.get("is_eol"):
            return True
        days = data.get("days_until_eol")
        if days is not None and days <= self._warning_days:
            return True
        return False

    @property
    def extra_state_attributes(self) -> dict[str, int | str | None]:
        """Return warning threshold and EOL date."""
        return {
            "warning_days": self._warning_days,
            "eol_date": self.coordinator.data.get("eol_date"),
        }
