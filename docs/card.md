# Dashboard card

## What it is today

The card is a placeholder: it shows the title "Roborock Dashboard" and the
version number. It does not show anything about your vacuum yet.

## Adding it

Add it to a dashboard as a manual card:

```yaml
type: custom:roborock-dashboard-card
```

It needs no other settings.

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

- the current clean shown in the card;
- a history of past cleans with a timeline for each record;
- one card with panels for them;
- the map of a clean shown from an image entity;
- statistics and consumables with the reset buttons of the core integration;
- later, controls (cleaning modes, dock and other settings), each as its own
  reviewed step.

The data for the current clean is already served by the
[websocket API](websocket.md).
