"""Constants for the endoflife.date integration."""

DOMAIN = "endoflife.date"
API_BASE_URL = "https://endoflife.date/api/v1/products"

CONF_PRODUCT = "product"
CONF_CYCLE = "cycle"
CONF_WARNING_DAYS = "warning_days"
CONF_SCAN_INTERVAL = "scan_interval"

DEFAULT_WARNING_DAYS = 90
DEFAULT_SCAN_INTERVAL_HOURS = 12

PLATFORMS = ["sensor", "binary_sensor", "button"]
