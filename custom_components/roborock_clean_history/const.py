"""Constants for Roborock Clean History."""

DOMAIN = "roborock_clean_history"
ROBOROCK_DOMAIN = "roborock"

STORAGE_VERSION = 1

CONF_RETENTION = "retention_cleans"
CONF_LIVE_INTERVAL = "live_refresh_seconds"
DEFAULT_RETENTION = 100
DEFAULT_LIVE_INTERVAL = 15

CARD_URL = f"/{DOMAIN}/roborock-clean-history-card.js"

# Core Roborock announces each coordinator it adds on this signal, formatted
# with the core config entry id.
SIGNAL_COORDINATOR_ADDED = "roborock_coordinator_added_{}"
