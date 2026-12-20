"""Config flow and options flow for endoflife.date."""
from __future__ import annotations

from typing import Any

import aiohttp
import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)

from .catalog import get_catalog_store
from .const import (
    API_BASE_URL,
    CONF_CYCLE,
    CONF_PRODUCT,
    CONF_SCAN_INTERVAL,
    CONF_WARNING_DAYS,
    DEFAULT_SCAN_INTERVAL_HOURS,
    DEFAULT_WARNING_DAYS,
    DOMAIN,
)


class EndOfLifeConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Config flow using local catalog search only."""

    VERSION = 1

    def __init__(self) -> None:
        self._selected_product: str | None = None
        self._products: list[str] = []

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> EndOfLifeOptionsFlow:
        """Return the options flow."""
        return EndOfLifeOptionsFlow()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Step 1: select or search product from local catalog."""
        catalog = get_catalog_store(self.hass)
        if not self._products:
            self._products = await catalog.async_get_products()

        if user_input is not None:
            raw_query = user_input[CONF_PRODUCT].strip()
            resolved = catalog.resolve_alias(raw_query)
            matches = catalog.search_products(resolved, limit=1)
            self._selected_product = matches[0] if matches else resolved
            return await self.async_step_cycle()

        product_field: Any = (
            SelectSelector(
                SelectSelectorConfig(
                    options=[SelectOptionDict(value=p, label=p) for p in self._products],
                    mode=SelectSelectorMode.DROPDOWN,
                    custom_value=True,
                )
            )
            if self._products
            else str
        )

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({vol.Required(CONF_PRODUCT): product_field}),
        )

    async def async_step_cycle(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Step 2: select release cycle from cached catalog."""
        errors: dict[str, str] = {}
        assert self._selected_product is not None
        product = self._selected_product
        catalog = get_catalog_store(self.hass)
        cycles = await catalog.async_get_cycles(product)

        if user_input is not None:
            cycle = user_input[CONF_CYCLE].strip()
            unique_id = f"{product}_{cycle}"
            await self.async_set_unique_id(unique_id)
            self._abort_if_unique_id_configured()

            session = async_get_clientsession(self.hass)
            url = f"{API_BASE_URL}/{product}/releases/{cycle}"
            try:
                async with session.get(url, timeout=aiohttp.ClientTimeout(total=10)) as resp:
                    if resp.status == 404:
                        errors["base"] = "not_found"
                    elif resp.status != 200:
                        errors["base"] = "cannot_connect"
            except (aiohttp.ClientError, TimeoutError):
                errors["base"] = "cannot_connect"

            if not errors:
                return self.async_create_entry(
                    title=f"{product} {cycle}",
                    data={
                        CONF_PRODUCT: product,
                        CONF_CYCLE: cycle,
                        CONF_WARNING_DAYS: user_input[CONF_WARNING_DAYS],
                        CONF_SCAN_INTERVAL: user_input[CONF_SCAN_INTERVAL],
                    },
                )

        cycle_field: Any = (
            SelectSelector(
                SelectSelectorConfig(
                    options=[SelectOptionDict(value=c, label=c) for c in cycles],
                    mode=SelectSelectorMode.DROPDOWN,
                    custom_value=True,
                )
            )
            if cycles
            else str
        )

        schema = vol.Schema(
            {
                vol.Required(CONF_CYCLE): cycle_field,
                vol.Optional(CONF_WARNING_DAYS, default=DEFAULT_WARNING_DAYS): vol.All(
                    vol.Coerce(int), vol.Range(min=1, max=730)
                ),
                vol.Optional(
                    CONF_SCAN_INTERVAL, default=DEFAULT_SCAN_INTERVAL_HOURS
                ): vol.All(vol.Coerce(int), vol.Range(min=1, max=168)),
            }
        )

        return self.async_show_form(
            step_id="cycle",
            data_schema=schema,
            description_placeholders={"product": product},
            errors=errors,
        )


class EndOfLifeOptionsFlow(config_entries.OptionsFlowWithReload):
    """Handle options for an existing endoflife.date entry with auto-reload."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Manage warning threshold and polling interval."""
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)

        current_warning = self.config_entry.options.get(
            CONF_WARNING_DAYS,
            self.config_entry.data.get(CONF_WARNING_DAYS, DEFAULT_WARNING_DAYS),
        )
        current_interval = self.config_entry.options.get(
            CONF_SCAN_INTERVAL,
            self.config_entry.data.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL_HOURS),
        )

        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Optional(CONF_WARNING_DAYS, default=current_warning): vol.All(
                        vol.Coerce(int), vol.Range(min=1, max=730)
                    ),
                    vol.Optional(CONF_SCAN_INTERVAL, default=current_interval): vol.All(
                        vol.Coerce(int), vol.Range(min=1, max=168)
                    ),
                }
            ),
        )
