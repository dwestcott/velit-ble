# Velit Bluetooth — ESPHome BLE Controller

Custom ESPHome components for controlling [Velit](https://velitcamping.com) camping HVAC products via Bluetooth Low Energy, enabling remote control through Home Assistant over WiFi/VPN.

Protocols were reverse-engineered from Bluetooth packet captures and validated against the community Home Assistant integration by [John Freeborg](https://github.com/JohnFreeborg) ([forum thread](https://www.fordtransitusaforum.com/threads/looking-for-testers-homeassistant-integration-for-velit-a-c.107318/)).

## Supported Devices

| Device | Status | Component |
|--------|--------|-----------|
| Velit 3000R Air Conditioner | ✅ Tested | `velit_ac` |
| Velit Diesel Heater | ✅ Tested | `velit_heater` |

## Architecture

```
You (remote) → VPN → Home Assistant → ESP32 (WiFi) → BLE → Velit Device
```

A single ESP32 board placed within BLE range of your Velit units bridges WiFi to Bluetooth. It connects to both the AC and heater simultaneously and exposes native Home Assistant climate controls, sensors, and buttons. You control everything from the HA dashboard — locally or remotely over VPN.

## Hardware Requirements

- **ESP32-C6** development board (or any ESP32 variant with BLE support)
- USB cable for initial flashing
- Placement within ~30ft / 10m of both Velit units
- Both devices use GATT service `0xFFE0` — one ESP32 handles both

## Quick Start

1. Copy `secrets.yaml.example` to `secrets.yaml` and fill in your WiFi credentials and device MAC addresses
2. Install ESPHome: `pip install esphome`
3. Compile and flash: `esphome run velit-controller.yaml`
4. Add the device in Home Assistant

Needs ESPHome 2026.10 or later.

To use the components in your own config instead of cloning the repo, pin a release:

```yaml
external_components:
  - source:
      type: git
      url: https://github.com/dwestcott/velit-ble
      ref: v0.5.8
    components: [velit_ac, velit_heater]
```

v0.5.8 is the release we run. Changes on `main` since then have been compiled but not run on hardware:

- AC Heat and Dry are off by default (`supports_heat: true` / `supports_dry: true` under the `velit_ac` climate brings them back)
- An AC set to °C is now handled; earlier versions assumed °F. We have no °C unit to test with
- AC ambient temperature reads unknown after 60 s without a reply
- The AC's lowest selectable temperature is 17 °C (63 °F), matching the unit

> **Note:** If using ESPHome 2026.x on macOS via Homebrew, you may need to install missing build dependencies into the ESPHome virtualenv:
> ```
> /opt/homebrew/Cellar/esphome/*/libexec/bin/python -m pip install littlefs-python "fatfs-ng>=0.1.14"
> ```

## Finding Your Device MAC Addresses

Use nRF Connect or check ESPHome BLE tracker logs. Velit devices advertise as `VELIT`, `VLIT`, or `D30`. The AC typically has a name like `KT2024XXXXXXXXX`.

## Home Assistant Entities

### Climate — `Velit AC`
- **Modes:** Off, Cool, Fan Only. Heat and Dry are optional, for other models: our 3000R doesn't accept Heat, and Dry is untested
- **Presets:** None, ECO, Sleep, Boost (TURBO)
- **Fan Speeds:** 1–5
- **Swing:** Off, Vertical *(mapping corrected in v0.3.2 — it was inverted; see [PROTOCOL.md § Swing](PROTOCOL.md#swing-0x10))*
- **Temperature Range:** 17–30°C (63–86°F)
- **Current Temperature:** Ambient sensor reading

### Climate — `Velit Heater`
- **Modes:** Off, Heat, Fan Only (ventilation; no effect from Standby on our 4000P, firmware 3.80)
- **Presets:** Manual, Thermostat (custom presets since v0.5.4; were None/Home)
- **Fan/Gear:** 1–5
- **Temperature Range:** 4–37°C (40–99°F)
- **Current Temperature:** Inlet sensor reading; blank after 60 s without a valid reply
- **Action:** Heating (Normal, Cleaning), Idle (Overtemp Standby), Fan (Cooling Down), Off
- **Cooling Down** shows as Off (the burner is out; the fan is clearing heat)
- **Heat** starts the heater in its current mode, so Thermostat stays Thermostat
- **Polling:** `update_interval` (5 s) during transitions and for 60 s after a command;
  `idle_interval` (default 15 s) in Standby / Normal / Overtemp Standby

### AC Supplementary Entities
| Entity | Type | Description |
|--------|------|-------------|
| `Velit AC Swing` | Switch | Swing vane oscillation on/off |
| `Velit AC Swing Jog` | Button | Pulses swing on→off to **aim** the vanes. Tap repeatedly to walk them into position |
| `Velit AC Swing Jog Duration` | Number | Jog pulse length, 400–3000 ms (default 600). Values under 400 ms are clamped by the AC's command throttle |
| `Velit AC Vent` | Button | Selects Vent mode. No effect on our 3000R |
| `Velit AC Ambient Temperature` | Sensor | Ambient °C; unknown after 60 s without a reply |
| `Velit AC BLE Connected` | Binary Sensor | GATT connection status |

### Heater Supplementary Entities
| Entity | Type | Description |
|--------|------|-------------|
| `Velit Heater Voltage` | Sensor | Supply voltage (V) |
| `Velit Heater Fan RPM` | Sensor | Fan speed (RPM). Always 0 on firmware 3.80 |
| `Velit Heater Inlet Temperature` | Sensor | Inlet air temp (°C) |
| `Velit Heater Casing Temperature` | Sensor | Heat-exchanger casing temp (°C); the combustion indicator (v0.5.7) |
| `Velit Heater Outlet Temperature` | Sensor | Outlet air temp at the heater (°C) (v0.5.7) |
| `Velit Heater Altitude` | Sensor | Barometric altitude (ft) |
| `Velit Heater Fault` | Text Sensor | Active fault name |
| `Velit Heater State` | Text Sensor | Machine state (Standby/Normal/Cooling Down/etc.) |
| `Velit Heater Ventilation Start/Stop` | Buttons | Fan without combustion. No effect from Standby on firmware 3.80 |
| `Velit Heater Mode` | Text Sensor | Manual or Thermostat |
| `Velit Heater Fuel Prime Start/Stop` | Buttons | Runs the fuel pump without ignition; stops after 30 s |
| `Velit Heater Cleaning Cycle` | Button | High-temperature burn-off; can't be stopped once started. Untested on our heater |
| `Velit Heater Failed Starts` | Sensor | Starts in a row that didn't light |
| `Velit Heater Start Locked Out` | Binary Sensor | Start guard has tripped |
| `Velit Heater Reset Start Lockout` | Button | Clears the start guard |
| `Velit Heater Shutdown Failed` | Binary Sensor | An Off was sent 5 times and the heater kept running |
| `Velit Heater ECU Awaiting First Run` | Binary Sensor | Readings are placeholders until the heater has run once |
| `Velit Heater BLE Connected` | Binary Sensor | GATT connection status |
| `Velit Heater Firmware` | Text Sensor | Heater controller firmware (func `0x6A`), e.g. `3.80`. Retried every 30 s while the heater answers `FFFF`; raw reply via `get_firmware_reply()` |

Numeric getters (`get_voltage()`, `get_fan_rpm()`, `get_inlet_temp_c()`, `get_casing_temp_c()`, `get_outlet_temp_c()`, `get_altitude()`)
return `NAN` (HA: unknown) after 60 s without a valid reply, instead of the last value forever.
`0xFFFF` "sensor unavailable" readings are skipped.

### Heater safety behavior (v0.5.8)

- **Quick status after a command.** The heater acknowledges a command without saying what changed, so
  its status is asked for 0.8 s, 2.2 s and 3.6 s after the last command (stopping at the first
  change) instead of up to 5 s later. Only states the heater reports are published.
- **Off is resent until confirmed.** `shutdown()` is sent ahead of everything else and repeated
  every 8 s (5 tries) until a status reply shows the heater has left Normal / Overtemp Standby,
  including after a BLE reconnect. An Off that cannot be delivered for 5 min is dropped.
  `is_shutdown_failed()` reports a heater that kept running.
- **Commands while disconnected are rejected**, not queued and silently dropped.
- **Start guard.** `startup()` is refused when disconnected, before the first status, and in
  Normal / Cooling Down / Cleaning. Each start is tracked: *lit* = casing ≥ 65 °C and ≥ 30 °C
  above its low point (or 20 min in Normal with no fault). A start that ends in a new fault, or
  stops after more than 3 min in Normal without lighting, counts as failed
  (`get_failed_starts()`). With `max_failed_starts` > 0, that many in a row refuse further starts
  (component default 2; the example config sets 0, count only)
  for `start_lockout` (`is_start_locked_out()`, `reset_start_lockout()`). Why: the ECU pumps fuel
  through the glow phase before flame is confirmed and has no retry cap, so repeated unlit starts
  flood the burner. The guard only sees starts made through this component, and its counters are
  RAM-only (an ESP reboot clears them).
- **Fuel prime** sends an explicit stop 30 s after start, resent until acknowledged.
- **Placeholder telemetry.** Before its first run after a power cycle the heater reports a supply
  voltage under 9 V with dummy casing/outlet values; these read as unknown and
  `is_ecu_placeholder()` is true.
- `resend_setpoint()` re-sends the setpoint unchanged (velit-hass reports this clears a
  panel-only "Err 16"); `probe_emissions()` sends the app's hidden `0x0C` query and logs the reply.

### Heater Fault Codes
| Code | Fault | Code | Fault |
|------|-------|------|-------|
| 0 | No Fault | 8 | Fan Fault |
| 1 | Ignition Failure | 9 | Inlet Temp Sensor |
| 2 | Abnormal Flame Out | 10 | Glow Plug |
| 3 | Voltage Deviation | 11 | Ambient Temp Anomaly |
| 4 | Heat Exchanger Temp | 12 | Altitude Out of Range |
| 5 | Ignition Sensor | 13 | Fan Blockage |
| 6 | Outlet Temp Sensor | 14 | CO Exceeded |
| 7 | Fuel Pump | 15 | LIN Communication |

## BLE Protocol

Both devices share the same GATT service (`0xFFE0`) but use completely different application-layer protocols. The AC uses fixed 9-byte frames while the heater uses variable-length frames with device addressing and 16-bit checksums.

See [PROTOCOL.md](PROTOCOL.md) for the complete reverse-engineered specification.

See [HARDWARE-FINDINGS.md](HARDWARE-FINDINGS.md) for what we have and have not confirmed on a 3000R AC and a 4000P heater.

## Project Structure

```
velit-ble/
├── velit-controller.yaml          # Main ESPHome config (both devices)
├── secrets.yaml.example           # WiFi credentials template
├── PROTOCOL.md                    # Full BLE protocol specification
├── HARDWARE-FINDINGS.md           # What we have and have not confirmed on hardware
├── README.md
├── LICENSE
└── components/
    ├── velit_ac/                   # AC custom component
    │   ├── __init__.py
    │   ├── climate.py
    │   ├── switch.py
    │   ├── velit_ac.h
    │   └── velit_ac.cpp
    └── velit_heater/               # Heater custom component
        ├── __init__.py
        ├── climate.py
        ├── velit_heater.h
        └── velit_heater.cpp
```

## License

[MIT](LICENSE)
