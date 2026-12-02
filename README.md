<p align="center"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/infy1995/roborock-dashboard/main/custom_components/roborock_dashboard/brand/dark_logo%402x.png"><img alt="Roborock Dashboard" src="https://raw.githubusercontent.com/infy1995/roborock-dashboard/main/custom_components/roborock_dashboard/brand/logo%402x.png" width="420"></picture></p>

# Roborock Dashboard

Home Assistant custom integration and dashboard card for operating Roborock
vacuums from one place, built on the core Roborock integration. Today it
provides the groundwork for the live clean timeline and a placeholder card; it
only reads data that integration already holds, needs no extra cloud account or
credentials, and never sends commands to your vacuum.

## What you get

This is an early skeleton. Today it provides:

- a config flow and options (see "Setup");
- the attachment to the vacuums of the core Roborock integration (read-only);
- parsing of the clean timeline that the robot reports, and a data source that
  fetches it (groundwork, not shown anywhere yet);
- a placeholder dashboard card, registered automatically.

Planned for later stages, not available yet: the current clean with its live
timeline, a history of past cleans with a timeline for each record, one card
with panels for them, the map of a clean shown from an image entity,
statistics and consumables with the reset buttons of the core integration, and
later controls (cleaning modes, dock and other settings), each as its own
reviewed step.

## Requirements

- Home Assistant 2026.10 or newer.
- The core Roborock integration, already set up.
- A vacuum that uses the Roborock V1 protocol.

## Installation

1. In HACS (or the built-in Marketplace that replaces it from Home Assistant
   2026.11), add a custom repository: `https://github.com/infy1995/roborock-dashboard`,
   category Integration.
2. Download Roborock Dashboard.
3. Restart Home Assistant.

As a shortcut for step 1, use the button for your Home Assistant version. Both
need [My Home Assistant](https://my.home-assistant.io/) to be configured.

Marketplace (Home Assistant 2026.11 and later):

[![Open your Home Assistant instance and open a repository inside the Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=infy1995&repository=roborock-dashboard&category=integration)

HACS (Home Assistant 2026.10):

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=infy1995&repository=roborock-dashboard&category=integration)

Inclusion in the default HACS catalog is not planned yet.

## Setup

Go to Settings > Devices & services > Add integration and choose Roborock
Dashboard. No account or credentials are asked for. Setup stops with a
message if the core Roborock integration is not set up. Only one
configuration is possible.

Options (Configure on the integration):

- Cleans to keep per vacuum: 10 to 1000, default 100. Older cleans are removed
  from the history.
- Live refresh interval: 5 to 120 seconds, default 15. How often the live map
  is refreshed while a vacuum is cleaning.

## Adding the card

The integration serves the card and registers it as a dashboard resource
(`/roborock_dashboard/roborock-dashboard-card.js`, a JavaScript
module) automatically; if your dashboard resources are defined in YAML, it is
added as an extra module instead. Add it to a dashboard as a manual card:

```yaml
type: custom:roborock-dashboard-card
```

For now this shows a placeholder with the version number.

## Upgrading from Roborock Clean History

The project was renamed from Roborock Clean History to Roborock Dashboard in
version 0.2.0, with a new integration domain (`roborock_dashboard`), a new card
(`roborock-dashboard-card`) and a new repository. Nothing was stored yet, so
there is no data to migrate. To switch:

1. Settings > Devices & services > Roborock Clean History: delete the
   integration.
2. Settings > Dashboards > Resources (advanced mode): delete the old
   `/roborock_clean_history/...` resource if it is still listed.
3. In HACS (or the Marketplace), remove (uninstall) the downloaded Roborock
   Clean History, or delete the folder `custom_components/roborock_clean_history`
   by hand, then restart Home Assistant. Removing only the repository entry
   leaves the old integration installed.
4. In HACS (or the Marketplace), remove the old custom repository entry
   (`https://github.com/infy1995/roborock-clean-history`), add
   `https://github.com/infy1995/roborock-dashboard` (category Integration),
   download Roborock Dashboard and restart Home Assistant.
5. Settings > Devices & services > Add integration: add Roborock Dashboard.
6. In your dashboards, change `type: custom:roborock-clean-history-card` to
   `type: custom:roborock-dashboard-card`.

## Privacy and how it works

The integration reads the data the core Roborock integration already holds
for your vacuums. It stores no tokens or credentials, contacts no service of
its own, and nothing leaves Home Assistant.

## Troubleshooting and support

To see what the integration is doing, enable debug logging: on the integration's
page (Settings > Devices & services > Roborock Dashboard) choose "Enable
debug logging", reproduce the problem, then disable it again to download the
log. Or add this to `configuration.yaml` and restart:

```yaml
logger:
  logs:
    custom_components.roborock_dashboard: debug
```

The log only names vacuums by the last four characters of their id and never
includes tokens or your account email, but check it before attaching it to an
issue and remove anything private.

Open an issue at
<https://github.com/infy1995/roborock-dashboard/issues> with your robot
model, Home Assistant version and integration version, and say whether the
core Roborock integration works. Remove tokens, your account email and maps
from logs before pasting them. For security reports see `SECURITY.md`. To
work on the project, see `CONTRIBUTING.md`.

## License and disclaimer

MIT, see `LICENSE`. This project is unofficial and is not affiliated with,
endorsed by, or sponsored by Roborock.
