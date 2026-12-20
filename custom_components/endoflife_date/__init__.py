"""The endoflife.date integration."""
from __future__ import annotations

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, ServiceCall

from .catalog import get_catalog_store
from .const import (
    CONF_CYCLE,
    CONF_NOTES,
    CONF_PRODUCT,
    CONF_SCAN_INTERVAL,
    CONF_SOURCE,
    CONF_TARGET_DATE,
    DEFAULT_SCAN_INTERVAL_HOURS,
    DOMAIN,
    PLATFORMS,
    SERVICE_REFRESH_CATALOG,
    SOURCE_API,
)
from .coordinator import EndOfLifeCoordinator

type EndOfLifeConfigEntry = ConfigEntry[EndOfLifeCoordinator]


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    """Set up local catalog store and catalog refresh service."""
    catalog = get_catalog_store(hass)
    await catalog.async_load()

    if not hass.services.has_service(DOMAIN, SERVICE_REFRESH_CATALOG):

        async def _handle_refresh_catalog(call: ServiceCall) -> None:
            include_cycles = bool(call.data.get("include_cycles", True))
            await catalog.async_refresh_all(include_existing_cycles=include_cycles)

        hass.services.async_register(
            DOMAIN,
            SERVICE_REFRESH_CATALOG,
            _handle_refresh_catalog,
            schema=vol.Schema({vol.Optional("include_cycles", default=True): bool}),
        )

    return True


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
        source=entry.data.get(CONF_SOURCE, SOURCE_API),
        target_date=entry.data.get(CONF_TARGET_DATE),
        notes=entry.data.get(CONF_NOTES),
    )

    await coordinator.async_config_entry_first_refresh()

    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: EndOfLifeConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
