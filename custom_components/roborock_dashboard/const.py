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
# Core polls at about the live interval; an update this much early still counts.
THROTTLE_SLACK_SECONDS = 1.0
# After a clean the dock keeps working. The timeline is read until the robot has
# shown no dock activity for the quiet time, at most for the maximum after the
# end of the clean.
LIVE_TAIL_QUIET_SECONDS = 120
LIVE_TAIL_MAX_SECONDS = 900

CARD_URL = f"/{DOMAIN}/roborock-dashboard-card.js"

# Core Roborock announces each coordinator it adds on this signal, formatted
# with the core config entry id.
SIGNAL_COORDINATOR_ADDED = "roborock_coordinator_added_{}"

# Dispatched by the setup once a manager exists for a vacuum, formatted with
# our config entry id; the entity platforms add the entities for it.
SIGNAL_MANAGER_ADDED = f"{DOMAIN}_manager_added_{{}}"
