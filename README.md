# endoflife.date

Home Assistant custom integration for tracking product and release-cycle lifecycles using the [endoflife.date API v1](https://endoflife.date/docs/api/v1/).

## Features

- **No API key required** — polls the public `endoflife.date` v1 JSON API directly.
- **Two-step UI Config Flow** — Step 1 lists available products in a searchable dropdown (with custom slug fallback); Step 2 lists valid release cycles for the selected product.
- **Options Flow with auto-reload** — Adjust `warning_days` and `scan_interval` from the UI without removing and re-adding entries (`OptionsFlowWithReload`).
- **Full lifecycle dates** — Tracks standard End of Life (`eolFrom`), End of Active Support (`eoasFrom`), and End of Extended/Security Support (`eoesFrom`).
- **Grouped service devices** — All entities for a tracked `{product} {cycle}` are grouped under one device card with a link to `https://endoflife.date/{product}`.
- **Local brand icons** — Bundled `brand/` assets (`icon.png`, `icon@2x.png`, `dark_icon.png`, `dark_icon@2x.png`) for light and dark themes.

## Installation

### Marketplace / HACS (recommended)

1. Open **Settings → Marketplace** (or **HACS** on older Home Assistant releases).
2. Add `https://github.com/swetoast/ha-endoflife.date` as a custom repository (category: **Integration**).
3. Search for and install **endoflife.date**.
4. Restart Home Assistant.

### Manual

1. Download the latest release from [GitHub Releases](https://github.com/swetoast/ha-endoflife.date/releases).
2. Copy the `custom_components/endoflife.date/` directory into your Home Assistant `config/custom_components/` folder.
3. Restart Home Assistant.

## Configuration

1. Go to **Settings → Devices & services → Add integration**.
2. Search for **endoflife.date**.
3. **Step 1 — Select Product:** Choose a product slug (e.g., `ubuntu`, `debian`, `python`, `home-assistant`) or type a custom slug.
4. **Step 2 — Select Release Cycle:** Choose a cycle (e.g., `24.04`, `12`, `3.12`) and set:
   - **Warning threshold (`warning_days`)** — Days before EOL when the alert binary sensor turns `on` (default: `90`).
   - **Poll interval (`scan_interval`)** — How often to poll the API, in hours (default: `12`).

To change thresholds or polling later, click **Configure** on the integration entry.

## Entities

Each configured `{product} {cycle}` creates one service device with three entities:

| Platform | Entity Name | Description |
| --- | --- | --- |
| `sensor` | **Days until EOL** | Days remaining until `eolFrom` (negative when past EOL). |
| `binary_sensor` | **EOL alert** | `on` when the cycle is EOL or within `warning_days` (`device_class: problem`). |
| `button` | **Refresh now** | Forces an immediate refresh from the API. |

### Sensor Attributes

The **Days until EOL** sensor exposes:

- `product`, `cycle`
- `eol_date`, `is_eol`
- `eoas_date`, `days_until_eoas`, `is_eoas` (End of Active Support)
- `eoes_date`, `days_until_eoes`, `is_eoes` (End of Extended / Security Support)
- `is_lts`, `is_maintained`
- `release_date`, `latest_version`, `link`

## Example Automation

Notify when a tracked release enters your warning window or reaches EOL:

```yaml
alias: EOL Alert Notification
trigger:
  - platform: state
    entity_id: binary_sensor.ubuntu_24_04_eol_alert
    to: "on"
action:
  - service: notify.mobile_app_your_phone
    data:
      title: "EOL Warning"
      message: >
        {{ state_attr('sensor.ubuntu_24_04_days_until_eol', 'product') }}
        {{ state_attr('sensor.ubuntu_24_04_days_until_eol', 'cycle') }}
        reaches EOL on
        {{ state_attr('sensor.ubuntu_24_04_days_until_eol', 'eol_date') }}
        ({{ states('sensor.ubuntu_24_04_days_until_eol') }} days remaining).
```

## Note on Domain Name

This repository uses `endoflife.date` as the component folder and domain in `manifest.json`. Home Assistant core `hassfest` and strict domain validators normally restrict domains to lowercase letters, numbers, and underscores (`[a-z0-9_]+`).

## Support & Issues

Report bugs or feature requests at [swetoast/ha-endoflife.date/issues](https://github.com/swetoast/ha-endoflife.date/issues).

## License

MIT — see [`LICENSE`](LICENSE).
