# endoflife.date

Home Assistant custom integration for [endoflife.date API v1](https://endoflife.date/docs/api/v1/).

## Features
- Two-step config flow with product and release cycle dropdowns (plus custom slug fallback).
- Modern `OptionsFlowWithReload` to adjust `warning_days` and `scan_interval` with automatic reload.
- Tracks `eolFrom`, `eoasFrom` (active support), and `eoesFrom` (extended/security support).
- Typed `ConfigEntry` alias (`EndOfLifeConfigEntry`) and `translation_key` entities.
- Groups entities under a single service device (`Days until EOL`, `EOL alert`, `Refresh now`).
- Bundled local `brand/` icons (`icon.png`, `icon@2x.png`, `dark_icon.png`, `dark_icon@2x.png`).

## Installation
### Marketplace / HACS
1. Open **Settings -> Marketplace** (or HACS on older releases).
2. Add `https://github.com/swetoast/ha-endoflife.date` as a custom repository (type: Integration).
3. Install **endoflife.date** and restart Home Assistant.
4. Go to **Settings -> Devices & services -> Add integration -> endoflife.date**.
