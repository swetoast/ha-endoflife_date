"""Config flow and options flow for endoflife.date."""
from __future__ import annotations

from datetime import date
from typing import Any

import aiohttp
import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers.selector import (
    DateSelector,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
)

from .catalog import get_catalog_store
from .const import (
    API_BASE_URL,
    CONF_CYCLE,
    CONF_NOTES,
    CONF_PRODUCT,
    CONF_SCAN_INTERVAL,
    CONF_SOURCE,
    CONF_TARGET_DATE,
    CONF_WARNING_DAYS,
    DEFAULT_SCAN_INTERVAL_HOURS,
    DEFAULT_WARNING_DAYS,
    DOMAIN,
    SOURCE_API,
    SOURCE_MANUAL,
)


class EndOfLifeConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Config flow using local catalog search with manual fallback."""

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
        """Step 1: pick mode (local DB search or manual) and product/query."""
        catalog = get_catalog_store(self.hass)
        if not self._products:
            self._products = await catalog.async_get_products()

        if user_input is not None:
            mode = user_input.get(CONF_SOURCE, SOURCE_API)
            raw_query = user_input[CONF_PRODUCT].strip()
            if mode == SOURCE_MANUAL:
                self._selected_product = raw_query.lower() or "manual"
                return await self.async_step_manual()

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

        schema = vol.Schema(
            {
                vol.Required(CONF_SOURCE, default=SOURCE_API): SelectSelector(
                    SelectSelectorConfig(
                        options=[
                            SelectOptionDict(value=SOURCE_API, label="Local DB / API search"),
                            SelectOptionDict(value=SOURCE_MANUAL, label="Manual local date"),
                        ],
                        mode=SelectSelectorMode.LIST,
                    )
                ),
                vol.Required(CONF_PRODUCT): product_field,
            }
        )

        return self.async_show_form(step_id="user", data_schema=schema)

    async def async_step_cycle(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Step 2: select release cycle from cached catalog (or switch to manual)."""
        errors: dict[str, str] = {}
        assert self._selected_product is not None
        product = self._selected_product
        catalog = get_catalog_store(self.hass)
        cycles = await catalog.async_get_cycles(product)

        if user_input is not None:
            cycle = user_input[CONF_CYCLE].strip()
            unique_id = f"{SOURCE_API}_{product}_{cycle}"
            await self.async_set_unique_id(unique_id)
            self._abort_if_unique_id_configured()

            from homeassistant.helpers.aiohttp_client import async_get_clientsession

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
                        CONF_SOURCE: SOURCE_API,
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

    async def async_step_manual(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Step 2 (manual): track hardware/products absent from endoflife.date."""
        assert self._selected_product is not None
        product = self._selected_product

        if user_input is not None:
            label = user_input[CONF_CYCLE].strip() or "manual"
            target_date = str(user_input[CONF_TARGET_DATE])
            unique_id = f"{SOURCE_MANUAL}_{product}_{label}"
            await self.async_set_unique_id(unique_id)
            self._abort_if_unique_id_configured()

            return self.async_create_entry(
                title=f"{product} {label}",
                data={
                    CONF_SOURCE: SOURCE_MANUAL,
                    CONF_PRODUCT: product,
                    CONF_CYCLE: label,
                    CONF_TARGET_DATE: target_date,
                    CONF_NOTES: user_input.get(CONF_NOTES, "").strip(),
                    CONF_WARNING_DAYS: user_input[CONF_WARNING_DAYS],
                    CONF_SCAN_INTERVAL: user_input[CONF_SCAN_INTERVAL],
                },
            )

        schema = vol.Schema(
            {
                vol.Required(CONF_CYCLE, default="hardware"): TextSelector(),
                vol.Required(CONF_TARGET_DATE, default=date.today().isoformat()): DateSelector(),
                vol.Optional(CONF_NOTES, default=""): TextSelector(),
                vol.Optional(CONF_WARNING_DAYS, default=DEFAULT_WARNING_DAYS): vol.All(
                    vol.Coerce(int), vol.Range(min=1, max=730)
                ),
                vol.Optional(
                    CONF_SCAN_INTERVAL, default=DEFAULT_SCAN_INTERVAL_HOURS
                ): vol.All(vol.Coerce(int), vol.Range(min=1, max=168)),
            }
        )

        return self.async_show_form(
            step_id="manual",
            data_schema=schema,
            description_placeholders={"product": product},
        )


class EndOfLifeOptionsFlow(config_entries.OptionsFlowWithReload):
    """Handle options for an existing endoflife.date entry with auto-reload."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Manage warning threshold, polling interval, and optional manual date."""
        is_manual = self.config_entry.data.get(CONF_SOURCE) == SOURCE_MANUAL

        if user_input is not None:
            if is_manual and CONF_TARGET_DATE in user_input:
                updated_data = {
                    **self.config_entry.data,
                    CONF_TARGET_DATE: str(user_input[CONF_TARGET_DATE]),
                    CONF_NOTES: str(user_input.get(CONF_NOTES, "")).strip(),
                }
                self.hass.config_entries.async_update_entry(
                    self.config_entry, data=updated_data
                )
            return self.async_create_entry(
                title="",
                data={
                    CONF_WARNING_DAYS: user_input[CONF_WARNING_DAYS],
                    CONF_SCAN_INTERVAL: user_input[CONF_SCAN_INTERVAL],
                },
            )

        current_warning = self.config_entry.options.get(
            CONF_WARNING_DAYS,
            self.config_entry.data.get(CONF_WARNING_DAYS, DEFAULT_WARNING_DAYS),
        )
        current_interval = self.config_entry.options.get(
            CONF_SCAN_INTERVAL,
            self.config_entry.data.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL_HOURS),
        )

        fields: dict[Any, Any] = {
            vol.Optional(CONF_WARNING_DAYS, default=current_warning): vol.All(
                vol.Coerce(int), vol.Range(min=1, max=730)
            ),
            vol.Optional(CONF_SCAN_INTERVAL, default=current_interval): vol.All(
                vol.Coerce(int), vol.Range(min=1, max=168)
            ),
        }
        if is_manual:
            fields[vol.Required(
                CONF_TARGET_DATE,
                default=self.config_entry.data.get(CONF_TARGET_DATE, date.today().isoformat()),
            )] = DateSelector()
            fields[vol.Optional(
                CONF_NOTES,
                default=self.config_entry.data.get(CONF_NOTES, ""),
            )] = TextSelector()

        return self.async_show_form(step_id="init", data_schema=vol.Schema(fields))
