# Automations

The "Clean timeline" event entity is the one to build automations on: its state
changes for every step the robot reports. See [Entities](entities.md) for all
event types and attributes.

Replace `event.my_vacuum_clean_timeline` with the entity of your vacuum. The
live timeline needs a supported robot, see
[Robot support](entities.md#robot-support).

## When the robot enters a room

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

How it works:

- The trigger is a plain state trigger. The event entity changes state for every
  event, so the trigger fires for each one.
- The condition picks the type. Change `segment_enter` to any other value from
  the [event types](entities.md#event-types).
- The message reads the attributes of the event. `segment_id` is the room number
  the robot uses, not the room name. `segment_id` and `battery` are empty for
  steps that do not carry them.

Steps arrive a little after they happened, so do not use them for anything that
has to react instantly. The `time` attribute holds the robot's own time of the
step.
