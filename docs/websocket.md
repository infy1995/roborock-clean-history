# Websocket API

Two commands of the Home Assistant websocket API serve the live clean of a
vacuum. They exist for the dashboard card, which does not use them yet. The API
is unstable while the integration is at version 0.x. The commands only read and,
like other websocket commands, need an authenticated connection.

## Input

Both commands take an `entity_id`: normally the vacuum entity of the core
Roborock integration. Any entity on the same vacuum device works, including the
entities of this integration.

```json
{"id": 1, "type": "roborock_dashboard/live", "entity_id": "vacuum.my_vacuum"}
```

## `roborock_dashboard/live`

Returns the current payload once, as the result of the command.

## `roborock_dashboard/subscribe_live`

```json
{"id": 2, "type": "roborock_dashboard/subscribe_live", "entity_id": "vacuum.my_vacuum"}
```

The command first returns an empty result, then sends an event message with the
current payload, and another one after every successful read of the timeline
and every change of the status fields. Each message carries the whole payload, not a
difference. End it with the standard `unsubscribe_events` command, passing the
`id` of the subscription.

## Payload

| Field | Type | Meaning |
| --- | --- | --- |
| `supports_live` | boolean | Whether the robot reports a live clean timeline. |
| `active` | boolean | Whether a clean is in progress. |
| `state` | string or null | The robot state as core reports it, for example `cleaning`. |
| `battery` | integer or null | Battery level in percent. |
| `area_m2` | number or null | Cleaned area in square metres, one decimal. |
| `duration_s` | integer or null | Clean time in seconds. |
| `begin` | integer or null | Start of the clean in the timeline (Unix time); null while the timeline is empty. |
| `room_id` | integer or null | The room being cleaned: the last one entered or started and not yet finished. |
| `events` | list | The steps of the timeline, in the order the robot sends them. |

Each item of `events`:

| Field | Type | Meaning |
| --- | --- | --- |
| `time` | integer | The robot's time of the step (Unix time). |
| `type` | string | An [event type](entities.md#event-types); `unknown` for a type this version does not know. |
| `raw_type` | integer | The type number the robot sent. |
| `values` | object | The integer [raw fields](entities.md#raw-fields), keyed by field number as a string. Battery (`"1"`) and room number (`"2"`) are here. |

The payload holds no device ids and no raw device data. `state`, `battery`,
`area_m2` and `duration_s` come from the status core holds; for a robot without
a live timeline `events` stays empty.

## Errors

| Code | When |
| --- | --- |
| `not_found` ("Vacuum not found") | The entity does not exist, has no device, or its device is not a vacuum this integration currently manages (for example while the integration is not loaded). |
| `invalid_format` | The request is malformed, for example `entity_id` is missing or not an entity id (Home Assistant's standard check). |

## Reloads

A subscription survives a reload of the integration (for example after changing
the options, or after the core Roborock integration reloads): it moves to the
new manager of the same vacuum and sends its payload.

Limitation: a manager that stops and is never replaced (for example when the
integration is removed or disabled, or the vacuum does not come back) does not
notify subscribers. They keep the last payload until they subscribe again, so a
client should resubscribe when the connection drops.
