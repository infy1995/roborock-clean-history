"""Constants for Roborock Dashboard."""

DOMAIN = "roborock_dashboard"
ROBOROCK_DOMAIN = "roborock"

STORAGE_VERSION = 1

CONF_RETENTION = "retention_cleans"
CONF_LIVE_INTERVAL = "live_refresh_seconds"
DEFAULT_RETENTION = 100
DEFAULT_LIVE_INTERVAL = 15
MIN_LIVE_INTERVAL = 5
MAX_LIVE_INTERVAL = 120

CARD_URL = f"/{DOMAIN}/roborock-dashboard-card.js"

# Core Roborock announces each coordinator it adds on this signal, formatted
# with the core config entry id.
SIGNAL_COORDINATOR_ADDED = "roborock_coordinator_added_{}"
