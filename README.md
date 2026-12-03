<p align="center"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/infy1995/roborock-dashboard/main/custom_components/roborock_dashboard/brand/dark_logo%402x.png"><img alt="Roborock Dashboard" src="https://raw.githubusercontent.com/infy1995/roborock-dashboard/main/custom_components/roborock_dashboard/brand/logo%402x.png" width="420"></picture></p>

# Roborock Dashboard

Home Assistant custom integration and dashboard card for your Roborock vacuums,
built on the core Roborock integration. It needs no extra cloud account or
credentials and never changes anything on your vacuum.

## What you get

This is an early version. For every vacuum:

- **Clean timeline** event entity: fires for every step the robot reports.
- **Last clean event** sensor: the type of the latest step.
- **Live timeline events** sensor: diagnostic count of the steps.

Also included is a dashboard card, which is only a placeholder for now. More
features arrive in later versions.

## Requirements

- Home Assistant 2026.10 or newer.
- The core Roborock integration, already set up.
- A vacuum that uses the Roborock V1 protocol.
- The live timeline needs a robot with the "clean timeline" feature; it is
  verified on a Roborock Saros 10R only.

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
Dashboard. The options (Configure on the integration) are described in
[Entities](https://github.com/infy1995/roborock-dashboard/blob/main/docs/entities.md#options).

## Adding the card

Add it to a dashboard as a manual card; the integration registers it for you:

```yaml
type: custom:roborock-dashboard-card
```

## Privacy

The integration reads the data the core Roborock integration holds for your
vacuums and asks the robot for its live clean timeline over core's connection.
It stores no tokens or credentials, contacts no service of its own and passes
your data to nobody.

## Documentation

- [Documentation index](https://github.com/infy1995/roborock-dashboard/blob/main/docs/README.md):
  all pages.
- [Entities](https://github.com/infy1995/roborock-dashboard/blob/main/docs/entities.md):
  attributes, event types, refresh behavior, robot support and options.
- [Automations](https://github.com/infy1995/roborock-dashboard/blob/main/docs/automations.md):
  an example built on the clean timeline.
- [Dashboard card](https://github.com/infy1995/roborock-dashboard/blob/main/docs/card.md):
  what it shows today and what is planned.
- [Troubleshooting](https://github.com/infy1995/roborock-dashboard/blob/main/docs/troubleshooting.md):
  debug logging, log messages and common checks.
- [Websocket API](https://github.com/infy1995/roborock-dashboard/blob/main/docs/websocket.md):
  the live clean commands for the card.

## Support

Open an issue at <https://github.com/infy1995/roborock-dashboard/issues>; see
[how to report a problem](https://github.com/infy1995/roborock-dashboard/blob/main/docs/troubleshooting.md#reporting-a-problem).
For security reports see
[SECURITY.md](https://github.com/infy1995/roborock-dashboard/blob/main/SECURITY.md).

## License and disclaimer

MIT, see [LICENSE](https://github.com/infy1995/roborock-dashboard/blob/main/LICENSE).
This project is unofficial and is not affiliated with, endorsed by, or
sponsored by Roborock.
