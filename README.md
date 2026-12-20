# endoflife.date

Home Assistant custom integration for [endoflife.date API v1](https://endoflife.date/docs/api/v1/).

## Features

- **Local catalog search and caching:** Persists product slugs and release cycles in `.storage/endoflife_date_catalog` with a 24-hour TTL and falls back to the local cache when the API is unreachable.
- **Alias resolution:** Maps common queries to canonical `endoflife.date` slugs.
- **Two-step config flow:** Select or search a product, then pick a release cycle (with custom-value fallback) and configure warning days and poll interval.
- **Automatic reload options:** Uses `OptionsFlowWithReload` to update `warning_days` and `scan_interval` without manual restarts.
- **Lifecycle entities:** Exposes `days_until_eol` (sensor), `eol_alert` (binary sensor), and `refresh_now` (button) grouped under a single service device, including `eolFrom`, `eoasFrom`, and `eoesFrom` metadata.
- **Catalog refresh action:** Registers `endoflife_date.refresh_catalog` (with optional `include_cycles`) to force-refresh the local database.
- **Bundled brand assets:** Supports `custom_components/endoflife_date/brand/` icons (`icon.png`, `icon@2x.png`, `dark_icon.png`, `dark_icon@2x.png`).

## Requirements

- Home Assistant `2026.3.0` or newer.
- Outbound HTTPS access to `https://endoflife.date/api/v1/products`.

## Installation

### Marketplace / HACS

1. Add `https://github.com/swetoast/ha-endoflife.date` as a custom repository (type: **Integration**).
2. Download **endoflife.date** and restart Home Assistant.
3. Go to **Settings -> Devices & services -> Add integration** and select **endoflife.date**.

### Manual

1. Copy `custom_components/endoflife_date/` into your Home Assistant `/config/custom_components/` directory (and keep `brand/` if you want local icons).
2. Remove any legacy `custom_components/endoflife_date/` folder.
3. Restart Home Assistant.

## Actions

- `endoflife_date.refresh_catalog`: Refreshes the cached product list and optionally cached release cycles (`include_cycles: true`).

## Troubleshooting

- **Invalid domain error:** Ensure the folder is `custom_components/endoflife_date/` and `manifest.json` uses `"domain": "endoflife_date"` while keeping `"name": "endoflife.date"`.
- **404 / not found on submit:** Verify the product and cycle exist in `/api/v1/products/{product}/releases/{cycle}`, or run `endoflife_date.refresh_catalog`.

## License

MIT License. See [LICENSE](LICENSE).
