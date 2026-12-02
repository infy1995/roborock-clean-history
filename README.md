# Roborock Clean History

Home Assistant custom integration that adds cleaning history on top of the
core Roborock integration: the current clean and a history of past cleans for
Roborock vacuums that use the V1 protocol. It is built on the core Roborock
integration, only reads data that integration already holds, and never sends
commands to your vacuum. It needs no extra cloud account or credentials.

## What you get

Version 0.1.0 is an early skeleton. Today it provides:

- a config flow and options (see "Setup");
- the attachment to the vacuums of the core Roborock integration (read-only);
- a placeholder dashboard card, registered automatically.

Planned for later stages, not available yet: the current clean, a list of past
cleans, a timeline of records, a card in the style of
[roborock-vacuum-map-card](https://github.com/domidyon/roborock-vacuum-map-card),
and a map for each record.

## Requirements

- Home Assistant 2026.10 or newer.
- The core Roborock integration, already set up.
- A vacuum that uses the Roborock V1 protocol.

## Installation

1. In HACS (or the built-in Marketplace that replaces it from Home Assistant
   2026.11), add a custom repository: `https://github.com/infy1995/roborock-clean-history`,
   category Integration.
2. Download Roborock Clean History.
3. Restart Home Assistant.

Inclusion in the default HACS catalog is not planned yet.

## Setup

Go to Settings > Devices & services > Add integration and choose Roborock
Clean History. No account or credentials are asked for. Setup stops with a
message if the core Roborock integration is not set up. Only one
configuration is possible.

Options (Configure on the integration):

- Cleans to keep per vacuum: 10 to 1000, default 100. Older cleans are removed
  from the history.
- Live refresh interval: 5 to 120 seconds, default 15. How often the live map
  is refreshed while a vacuum is cleaning.

## Adding the card

The integration serves the card and registers it as a dashboard resource
(`/roborock_clean_history/roborock-clean-history-card.js`, a JavaScript
module) automatically; if your dashboard resources are defined in YAML, it is
added as an extra module instead. Add it to a dashboard as a manual card:

```yaml
type: custom:roborock-clean-history-card
```

For now this shows a placeholder with the version number.

## Privacy and how it works

The integration reads the data the core Roborock integration already holds
for your vacuums. It stores no tokens or credentials, contacts no service of
its own, and nothing leaves Home Assistant.

## Troubleshooting and support

To see what the integration is doing, enable debug logging: on the integration's
page (Settings > Devices & services > Roborock Clean History) choose "Enable
debug logging", reproduce the problem, then disable it again to download the
log. Or add this to `configuration.yaml` and restart:

```yaml
logger:
  logs:
    custom_components.roborock_clean_history: debug
```

The log only names vacuums by the last four characters of their id and never
includes tokens or your account email, but check it before attaching it to an
issue and remove anything private.

Open an issue at
<https://github.com/infy1995/roborock-clean-history/issues> with your robot
model, Home Assistant version and integration version, and say whether the
core Roborock integration works. Remove tokens, your account email and maps
from logs before pasting them. For security reports see `SECURITY.md`. To
work on the project, see `CONTRIBUTING.md`.

## License and disclaimer

MIT, see `LICENSE`. This project is unofficial and is not affiliated with,
endorsed by, or sponsored by Roborock.
