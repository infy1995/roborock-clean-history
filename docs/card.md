# Dashboard card

The card shows one vacuum: its name and battery level, and a "Now" panel with
the current clean or the last one. It only shows; it controls nothing.

## Adding it

Add "Roborock Dashboard" from the card picker, or as a manual card, and choose
the vacuum in the card editor. The editor offers the vacuums of the core
Roborock integration. In YAML:

```yaml
type: custom:roborock-dashboard-card
entity: vacuum.my_vacuum
```

A card added with an earlier version has no `entity` and asks you to choose a
vacuum.

## While the vacuum cleans

- The headline is the room being cleaned, or the state of the vacuum if the room
  is not known.
- One line sums the clean up: state, area, duration and the time it began.
- Below it the steps of the clean, with their times. A step such as the start of
  a room carries the smaller steps that followed it; the newest are on top. The
  start of the room being cleaned reads "Kitchen, in progress".
- You see the latest of these groups with its four newest small steps. "Show
  earlier" shows all of them.

The robot reports far more steps than are worth reading, so the card follows
what the Roborock app shows. It also points out problems, marked in your theme's
warning colour: a robot error by name, a mop wash that did not finish with the
reason, and a skipped room. Some steps carry a second line, such as the mop wash
mode or the settings of a room.

A vacuum without the live clean timeline shows the headline and the summary
line, and says that it reports no steps (see
[Robot support](entities.md#robot-support)).

## Between cleans

The headline is the state of the vacuum, followed by the last clean in the
[clean history](entities.md#clean-history): the area including repeated passes,
the duration, the day and the time it ended. While the history is still empty
the card says so.

## Texts and values

- The card is in Polish if Home Assistant is, otherwise in English. The state of
  the vacuum is worded as Home Assistant words it.
- Colours and fonts come from your theme.
- Room names come from the current map of the vacuum. A room without a name
  there, for example of another floor, is shown by its number ("Room 16").
- A value the robot did not report shows as "–". A step or a code the card does
  not know is shown with its number.

## When there is no data

The card says what is wrong: no vacuum chosen, an entity that does not exist or
is not a vacuum of the Roborock integration, or data that could not be loaded.

After a lost connection or a restart of Home Assistant the card asks for its
data again by itself, and once more when the integration has finished loading.
Until then it may show the last data it had or say that there is none yet. If a
message about missing data stays, reload the browser page.

The [troubleshooting page](troubleshooting.md#the-card) lists what the card
writes to the browser console.

## How it is registered

You do not have to add a resource yourself. The integration serves the card at
`/roborock_dashboard/roborock-dashboard-card.js` (a JavaScript module) and
registers it automatically:

- If your dashboard resources are managed in the user interface, it is added as
  a dashboard resource. The address carries the integration version
  (`?v=<version>`), and the existing resource is updated after an update of the
  integration, so browsers fetch the new file. Reload the browser page after an
  update.
- If your dashboard resources are defined in YAML, they cannot be edited, so the
  card is added as an extra frontend module instead.

Releases include the built card. A copy of the source without a built card still
works, but the card is missing and a warning is logged (see
[Troubleshooting](troubleshooting.md)).

Removing the integration does not remove a resource it added; delete it under
Settings > Dashboards > Resources.

## Later versions

Features arrive in later versions. Planned, not available yet:

- a history of past cleans in the card, with details and a timeline for each;
- the map of a clean shown from an image entity;
- statistics and consumables with the reset buttons of the core integration;
- later, controls (cleaning modes, dock and other settings), each as its own
  reviewed step.
