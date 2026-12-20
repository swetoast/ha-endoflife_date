"""Constants for the endoflife.date integration."""

DOMAIN = "endoflife_date"
API_BASE_URL = "https://endoflife.date/api/v1/products"

CONF_PRODUCT = "product"
CONF_CYCLE = "cycle"
CONF_SOURCE = "source"
CONF_TARGET_DATE = "target_date"
CONF_NOTES = "notes"
CONF_WARNING_DAYS = "warning_days"
CONF_SCAN_INTERVAL = "scan_interval"

SOURCE_API = "api"
SOURCE_MANUAL = "manual"

DEFAULT_WARNING_DAYS = 90
DEFAULT_SCAN_INTERVAL_HOURS = 12
CATALOG_TTL_SECONDS = 86400

STORAGE_VERSION = 1
STORAGE_KEY_CATALOG = f"{DOMAIN}_catalog"

SERVICE_REFRESH_CATALOG = "refresh_catalog"

PLATFORMS = ["sensor", "binary_sensor", "button"]
