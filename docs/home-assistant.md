# Home Assistant Integration

## Setup

### 1. Create a Long-Lived Access Token

1. Go to your HA profile: `http://your-ha:8123/profile`
2. Scroll to "Long-Lived Access Tokens"
3. Create token, copy it
4. Add to `.env`: `HA_TOKEN=your_token_here`

### 2. Configure the Adapter

```yaml
# config/server.yaml
homeassistant:
  url: http://192.168.1.235:8123
  entity_allowlist: []         # Empty = allow all
  sensitive_domains:
    - lock
    - cover
    - alarm_control_panel
  request_timeout: 10.0
```

## Entity Allowlist

For security, restrict which entities voice commands can control:

```yaml
entity_allowlist:
  - light.living_room
  - light.bedroom
  - light.kitchen
  - switch.office_fan
  - climate.main_thermostat
  - media_player.sonos_kitchen
```

Empty list (`[]`) allows all entities.

## Sensitive Domains

Domains listed in `sensitive_domains` require confirmation before executing:

```
User: "Unlock the front door"
Satellite: "Action on lock requires confirmation. Are you sure you want to unlock lock.front_door?"
```

Default sensitive domains: `lock`, `cover`, `alarm_control_panel`

## Supported Commands

The intent router recognizes natural language for:

| Action | Example Phrases |
|--------|----------------|
| Turn on | "Turn on the kitchen light", "Switch on the fan" |
| Turn off | "Turn off the bedroom lamp", "Switch off the outlet" |
| Toggle | "Toggle the hallway light" |
| Brightness | "Set the light to 50%", "Dim the bedroom to 30%" |
| Temperature | "Set the thermostat to 72 degrees" |
| Open/Close | "Open the garage door", "Close the blinds" |
| Lock/Unlock | "Lock the front door" (requires confirmation) |
| Start/Stop | "Start the vacuum", "Stop the roomba" |
| Query | "What is the temperature?", "Is the garage open?" |

## Entity Resolution

The adapter tries to find entities by:
1. Exact friendly name match (case-insensitive)
2. Partial entity_id match
3. Constructed guess (`{domain}.{spoken_name}`)

For best results, give your HA entities clear friendly names.
