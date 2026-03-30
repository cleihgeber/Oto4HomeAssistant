# OtO Sprinkler — Home Assistant Integration

A custom Home Assistant integration for controlling [OtO Lawn](https://otolawn.com) smart sprinklers.

> **Note:** OtO does not currently offer an official public API. This integration uses endpoints
> discovered through network traffic analysis of the OtO mobile app. API behavior may change
> without notice. If you encounter issues, please [open an issue](https://github.com/cleihgeber/oto4homeassistant/issues).

---

## Features

- **Zone switches** — turn each watering zone on/off directly from Home Assistant
- **Battery sensor** — monitor your OtO device's battery level
- **Signal strength sensor** — track Wi-Fi connectivity
- **Next / Last run sensors** — see when your sprinkler is scheduled next and when it last ran
- **Services** — `start_zone`, `stop_zone`, `stop_all` for use in automations
- **Config flow** — set up via the HA UI (no YAML required)
- **Re-auth flow** — prompts you to re-enter credentials if the session expires
- **HACS compatible**

---

## Requirements

- Home Assistant 2024.1.0 or newer
- An active [OtO Lawn](https://otolawn.com) account
- At least one OtO sprinkler device registered in the OtO app

---

## Installation

### Via HACS (recommended)

1. Open **HACS** → **Integrations** → click the three-dot menu → **Custom repositories**
2. Add `https://github.com/cleihgeber/oto4homeassistant` as an **Integration**
3. Search for **OtO Sprinkler** and install it
4. Restart Home Assistant

### Manual

1. Download or clone this repository
2. Copy the `custom_components/oto` directory into your HA config's `custom_components/` folder:
   ```
   config/
   └── custom_components/
       └── oto/
           ├── __init__.py
           ├── api.py
           ├── config_flow.py
           ├── const.py
           ├── coordinator.py
           ├── manifest.json
           ├── sensor.py
           ├── strings.json
           ├── switch.py
           └── translations/
               └── en.json
   ```
3. Restart Home Assistant

---

## Configuration

1. Go to **Settings → Devices & Services → Add Integration**
2. Search for **OtO Sprinkler**
3. Enter your OtO Lawn account **email** and **password**
4. Click **Submit** — your devices and zones will be discovered automatically

### Options

After setup, click **Configure** on the integration to adjust:

| Option | Default | Description |
|--------|---------|-------------|
| Update interval | 30 s | How often to poll the OtO API |
| Default watering duration | 600 s | Duration used when a zone switch is turned on |

---

## Entities

### Switches (per zone, per device)

| Entity | Description |
|--------|-------------|
| `switch.oto_<serial>_zone_<id>` | Turn on to start watering; turn off to stop |

**Extra attributes:**

| Attribute | Description |
|-----------|-------------|
| `zone_id` | Zone identifier |
| `device_serial` | Device serial number |
| `default_duration_seconds` | Default run time |
| `last_run` | ISO timestamp of last watering |
| `water_usage` | Water used (gallons) |

### Sensors (per device)

| Entity | Unit | Description |
|--------|------|-------------|
| `sensor.oto_<serial>_battery_level` | % | Device battery |
| `sensor.oto_<serial>_signal_strength` | dBm | Wi-Fi signal (disabled by default) |
| `sensor.oto_<serial>_next_run` | timestamp | Next scheduled watering |
| `sensor.oto_<serial>_last_run` | timestamp | Last completed watering |

---

## Services

### `oto.start_zone`

Start watering a specific zone.

```yaml
service: oto.start_zone
data:
  device_serial: "ABC123456"
  zone_id: "zone-1"
  duration: 300   # seconds (optional, default: 600)
```

### `oto.stop_zone`

Stop watering a specific zone.

```yaml
service: oto.stop_zone
data:
  device_serial: "ABC123456"
  zone_id: "zone-1"
```

### `oto.stop_all`

Stop all active watering on a device.

```yaml
service: oto.stop_all
data:
  device_serial: "ABC123456"
```

---

## Automation Examples

### Skip watering if it just rained

```yaml
automation:
  - alias: "Skip OtO if rainy"
    trigger:
      - platform: time
        at: "06:00:00"
    condition:
      - condition: numeric_state
        entity_id: sensor.precipitation_today
        above: 5   # mm
    action:
      - service: oto.stop_all
        data:
          device_serial: "ABC123456"
```

### Water front lawn for 15 minutes every morning

```yaml
automation:
  - alias: "Morning front lawn watering"
    trigger:
      - platform: time
        at: "07:00:00"
    action:
      - service: oto.start_zone
        data:
          device_serial: "ABC123456"
          zone_id: "zone-1"
          duration: 900
```

---

## Troubleshooting

**Integration shows unavailable**
- Verify your OtO account credentials are correct
- Check that your OtO device is online in the OtO app
- Review Home Assistant logs under **Settings → System → Logs** and filter for `oto`

**Zones not appearing**
- Ensure you have created zones in the OtO mobile app before setting up this integration
- Try removing and re-adding the integration

**API errors in logs**
- The OtO API is unofficial and may change; check the [issue tracker](https://github.com/cleihgeber/oto4homeassistant/issues) for known issues

---

## Contributing

Pull requests are welcome! Please open an issue first for significant changes.

When contributing, note that `custom_components/oto/api.py` contains the endpoint URLs.
This is the only file that typically needs updating when OtO changes their backend.

---

## License

GNU General Public License v3.0 — see [LICENSE](LICENSE) for details.
