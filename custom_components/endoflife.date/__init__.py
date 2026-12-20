"""The endoflife.date integration."""
from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import (
    CONF_CYCLE,
    CONF_PRODUCT,
    CONF_SCAN_INTERVAL,
    DEFAULT_SCAN_INTERVAL_HOURS,
    PLATFORMS,
)
from .coordinator import EndOfLifeCoordinator

type EndOfLifeConfigEntry = ConfigEntry[EndOfLifeCoordinator]


async def async_setup_entry(hass: HomeAssistant, entry: EndOfLifeConfigEntry) -> bool:
    """Set up endoflife.date from a config entry."""
    scan_interval = entry.options.get(
        CONF_SCAN_INTERVAL,
        entry.data.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL_HOURS),
    )

    coordinator = EndOfLifeCoordinator(
        hass,
        product=entry.data[CONF_PRODUCT],
        cycle=entry.data[CONF_CYCLE],
        scan_interval_hours=scan_interval,
    )

    await coordinator.async_config_entry_first_refresh()

    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: EndOfLifeConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
