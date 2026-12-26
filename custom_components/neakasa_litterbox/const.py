"""Constants for neakasa_litterbox."""

from logging import Logger, getLogger

LOGGER: Logger = getLogger(__package__)

DOMAIN = "neakasa_litterbox"
MANUFACTURER = "Neakasa"
ATTRIBUTION = "Data provided by the Neakasa cloud"

DEFAULT_SCAN_INTERVAL_SECONDS = 600
MIN_SCAN_INTERVAL_SECONDS = 60
# An hour at the shortest interval, and ten at the default one.
STALE_CAT_POLLS = 60

DEFAULT_STATISTICS_LOOKBACK_DAYS = 7
MIN_STATISTICS_LOOKBACK_DAYS = 1
MAX_STATISTICS_LOOKBACK_DAYS = 30

# In the unit of the profile, kg or lb.
MIN_CAT_WEIGHT = 0.1
MAX_CAT_WEIGHT = 100

CONF_REGION = "region"
CONF_STATISTICS_LOOKBACK_DAYS = "statistics_lookback_days"

# Region codes are lowercase to satisfy HA's translation-key regex
# ([a-z0-9-_]+); the API client uppercases them when looking up the
# matching ``Region`` enum value in the SDK.
REGION_US = "us"
REGION_EU = "eu"
REGION_AP = "ap"
REGIONS: tuple[str, ...] = (REGION_US, REGION_EU, REGION_AP)
DEFAULT_REGION = REGION_US
