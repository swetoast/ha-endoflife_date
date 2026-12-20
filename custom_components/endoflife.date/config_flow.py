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
    """Handle a two-step config flow with product and cycle dropdowns."""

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

    async def _fetch_products(self) -> list[str]:
        """Fetch list of available product slugs from endoflife.date API v1."""
        session = async_get_clientsession(self.hass)
        async with session.get(
            API_BASE_URL,
            timeout=aiohttp.ClientTimeout(total=15),
            headers={"Accept": "application/json"},
        ) as response:
            if response.status != 200:
                raise aiohttp.ClientError(f"HTTP {response.status}")
            payload = await response.json()

        result = payload.get("result", payload)
        if isinstance(result, list):
            names: list[str] = []
            for item in result:
                if isinstance(item, str):
                    names.append(item)
                elif isinstance(item, dict) and item.get("name"):
                    names.append(str(item["name"]))
            return sorted(set(names))
        return []

    async def _fetch_cycles(self, product: str) -> list[str]:
        """Fetch available release cycles for a product."""
        session = async_get_clientsession(self.hass)
        url = f"{API_BASE_URL}/{product}"
        async with session.get(
            url,
            timeout=aiohttp.ClientTimeout(total=15),
            headers={"Accept": "application/json"},
        ) as response:
            if response.status == 404:
                return []
            if response.status != 200:
                raise aiohttp.ClientError(f"HTTP {response.status}")
            payload = await response.json()

        result = payload.get("result", payload)
        releases = result.get("releases", []) if isinstance(result, dict) else []
        return [str(r["name"]) for r in releases if isinstance(r, dict) and r.get("name")]

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Step 1: select or enter product slug."""
        errors: dict[str, str] = {}

        if not self._products:
            try:
                self._products = await self._fetch_products()
            except (aiohttp.ClientError, TimeoutError):
                errors["base"] = "cannot_connect"

        if user_input is not None:
            product = user_input[CONF_PRODUCT].strip().lower()
            self._selected_product = product
            return await self.async_step_cycle()

        if self._products:
            product_field: Any = SelectSelector(
                SelectSelectorConfig(
                    options=[
                        SelectOptionDict(value=p, label=p) for p in self._products
                    ],
                    mode=SelectSelectorMode.DROPDOWN,
                    custom_value=True,
                )
            )
        else:
            product_field = str

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({vol.Required(CONF_PRODUCT): product_field}),
            errors=errors,
        )

    async def async_step_cycle(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Step 2: select release cycle and thresholds."""
        errors: dict[str, str] = {}
        assert self._selected_product is not None
        product = self._selected_product

        cycles: list[str] = []
        try:
            cycles = await self._fetch_cycles(product)
        except (aiohttp.ClientError, TimeoutError):
            errors["base"] = "cannot_connect"

        if user_input is not None and not errors:
            cycle = user_input[CONF_CYCLE].strip()
            unique_id = f"{product}_{cycle}"
            await self.async_set_unique_id(unique_id)
            self._abort_if_unique_id_configured()

            session = async_get_clientsession(self.hass)
            url = f"{API_BASE_URL}/{product}/releases/{cycle}"
            try:
                async with session.get(
                    url, timeout=aiohttp.ClientTimeout(total=10)
                ) as response:
                    if response.status == 404:
                        errors["base"] = "not_found"
                    elif response.status != 200:
                        errors["base"] = "cannot_connect"
            except (aiohttp.ClientError, TimeoutError):
                errors["base"] = "cannot_connect"

            if not errors:
                data = {
                    CONF_PRODUCT: product,
                    CONF_CYCLE: cycle,
                    CONF_WARNING_DAYS: user_input[CONF_WARNING_DAYS],
                    CONF_SCAN_INTERVAL: user_input[CONF_SCAN_INTERVAL],
                }
                return self.async_create_entry(
                    title=f"{product} {cycle}",
                    data=data,
                )

        if cycles:
            cycle_field: Any = SelectSelector(
                SelectSelectorConfig(
                    options=[SelectOptionDict(value=c, label=c) for c in cycles],
                    mode=SelectSelectorMode.DROPDOWN,
                    custom_value=True,
                )
            )
        else:
            cycle_field = str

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
            self.config_entry.data.get(
                CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL_HOURS
            ),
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
