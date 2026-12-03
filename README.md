<p align="center"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/infy1995/roborock-dashboard/main/custom_components/roborock_dashboard/brand/dark_logo%402x.png"><img alt="Roborock Dashboard" src="https://raw.githubusercontent.com/infy1995/roborock-dashboard/main/custom_components/roborock_dashboard/brand/logo%402x.png" width="420"></picture></p>

# Roborock Dashboard

Home Assistant custom integration and dashboard card for operating Roborock
vacuums from one place, built on the core Roborock integration. Today it
provides the live clean timeline of your vacuum as entities and the groundwork
for the card; it needs no extra cloud account or credentials and never changes
anything on your vacuum.

## What you get

This is still an early version. Today it provides:

- a config flow and options (see "Setup");
- the attachment to the vacuums of the core Roborock integration (read-only);
- the live clean timeline of each vacuum: an event entity that fires for every
  step the robot reports, and two sensors (see "Entities");
- a live feed of the current clean for the future card (Home Assistant
  websocket commands, not used by anything you see yet);
- a placeholder dashboard card, registered automatically.

Planned for later stages, not available yet: the current clean shown in the
card, a history of past cleans with a timeline for each record, one card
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
  is refreshed while a vacuum is cleaning. The clean timeline entities use the
  same interval: at most one request per vacuum per interval (give or take a
  second), plus one right after a clean and one when reading stops.

## Entities

For every vacuum of the core Roborock integration, three entities are added
to its device page. Area, time and battery of a clean stay with the entities of
the core integration; these show what the robot reports step by step.

| Entity | Name | What it is |
| --- | --- | --- |
| `event.<vacuum>_clean_timeline` | Clean timeline | Fires one event for every new step of the clean timeline. |
| `sensor.<vacuum>_last_clean_event` | Last clean event | The type of the latest step. Attributes: `event_time`, `segment_id`, `battery`, `supports_live`, `room_id`. |
| `sensor.<vacuum>_live_timeline_events` | Live timeline events | Diagnostic: how many steps the timeline holds. |

The timeline is read when the core Roborock integration updates the vacuum,
while a clean runs. After the clean it keeps reading while the dock finishes
(emptying, mop handling), until the dock has been quiet for a while. A dock
action started on its own, outside a clean, is not read. Afterwards the
entities keep showing the last clean until the next one starts, which resets
them. If Home Assistant starts in the middle of a clean, the steps already
taken are not fired again.

Because the integration follows the core Roborock updates, core keeps polling
the vacuum even if all entities of the core integration are disabled.

A step appears in Home Assistant a little after it happened: the `time`
attribute is the time reported by the robot, while Home Assistant's history
shows when the step was read.

Event types:

| Type | Meaning |
| --- | --- |
| `clean_start` | The clean started. |
| `state_change` | The robot changed its state (for example cleaning, returning, charging). |
| `clean_resume` | The clean was started or resumed (observed, meaning not confirmed). |
| `task_end` | The clean task ended (observed, meaning not confirmed). |
| `segment_enter` | The robot entered a room. |
| `segment_clean_start` | The robot started cleaning a room. |
| `segment_clean_end` | The robot finished a room. |
| `segment_skipped` | A room was skipped. |
| `mop_wash_start`, `mop_wash_end` | The mop wash at the dock started or ended. |
| `dust_collection_start` | The dock started emptying the dust bin. |
| `mop_attach`, `mop_detach` | The mop was attached or detached. |
| `error` | The robot reported an error. |

Other types the robot reports (parameter changes, carpet handling, supplement
cleaning and more) have their own names in the event list. A type this
version does not know appears as `unknown` on the event entity and as
`unknown_event` on the sensor. Each event carries the attributes `time`,
`segment_id`, `battery`, `raw_type` (the number the robot sent) and `values`
(the remaining raw fields).

Robot support: the live timeline needs a robot that reports feature bit 91 (the
clean timeline). It is verified only on a Roborock Saros 10R. On other robots
the entities stay empty (`supports_live` is false) and no timeline requests are
sent; the rest of the integration works as before.

Example automation that fires whenever the robot enters a room:

```yaml
automation:
  - alias: Robot entered a room
    triggers:
      - trigger: state
        entity_id: event.my_vacuum_clean_timeline
    conditions:
      - condition: template
        value_template: >
          {{ trigger.to_state.attributes.event_type == 'segment_enter' }}
    actions:
      - action: notify.notify
        data:
          message: >
            Entered room {{ trigger.to_state.attributes.segment_id }},
            battery {{ trigger.to_state.attributes.battery }}%.
```

The event entity changes state for every event, so the trigger fires for each
one; the condition picks the type.

## Adding the card

The integration serves the card and registers it as a dashboard resource
(`/roborock_dashboard/roborock-dashboard-card.js`, a JavaScript
module) automatically; if your dashboard resources are defined in YAML, it is
added as an extra module instead. Add it to a dashboard as a manual card:

```yaml
type: custom:roborock-dashboard-card
```

For now this shows a placeholder with the version number.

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

With debug logging on, the live clean timeline writes lines such as
`Live timeline of ABCD: 12 events, 3 new` after each refresh and
`Live timeline refresh of ABCD failed: <error type>` when a request fails (the
old state is kept). If nothing appears while a clean runs, the robot probably
does not report feature bit 91.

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
