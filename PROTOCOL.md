# Velit BLE Protocol Specification

Reverse-engineered from Bluetooth packet captures and validated against the
community Home Assistant integration (velit-hass v0.0.1) by
[John Freeborg](https://github.com/JohnFreeborg).

Both the Velit 3000R AC and diesel heater use the same GATT service but
**completely different application-layer protocols**.

## GATT Service Structure (Shared by AC and Heater)

| Component | UUID | Properties |
|-----------|------|------------|
| Service | `0000FFE0-0000-1000-8000-00805F9B34FB` | Custom Velit service |
| Write Characteristic | `0000FFE2-0000-1000-8000-00805F9B34FB` | Write, Write w/o Response |
| Notify Characteristic | `0000FFE1-0000-1000-8000-00805F9B34FB` | Notify |

BLE advertisement names: `VELIT`, `VLIT`, `D30`

---

# AC Protocol (V1.01)

## Frame Format

All commands and responses use a fixed 9-byte frame:

```
Byte:   0     1     2     3     4     5     6     7     8
      +-----+-----+-----+-----+-----+-----+-----+-----+-----+
      | 5A  | 5A  | 06  | 01  | REG | VAL | CHK | 0D  | 0A  |
      +-----+-----+-----+-----+-----+-----+-----+-----+-----+
        "Z"   "Z"   LEN   CMD   reg   val   chk   CR    LF
```

- **Checksum:** `(sum of bytes 0-5) & 0xFF`
- **Read query:** `VAL = 0x00`, device responds with current value
- **Write/set:** `VAL = desired value`, device confirms via notification
- **Min inter-command interval:** 400ms
- **Response timeout:** 3 seconds

## AC Register Map

| Reg | Name | R/W | Values | Notes |
|-----|------|-----|--------|-------|
| `0x01` | Power | R/W | `0x01`=OFF, `0x02`=ON | |
| `0x02` | Mode | R/W | See mode table | Combined mode + preset |
| `0x03` | Set Point | R/W | °C: 17-30, °F: 63-86 | Device unit preserved |
| `0x04` | Fan Speed | R/W | 1-5 | TURBO auto-sets to 5 |
| `0x07` | Ambient Temp | R | °C value (read-only) | |
| `0x0B` | Fault Info | R | One byte | `0x00` in all 70 replies we captured; no fault seen yet |
| `0x10` | Swing | R/W | **`0x01`=ON, `0x02`=OFF** | ⚠️ Corrected 2026-08-03 — previously documented (and coded) the other way round. Hardware-verified on a 3000R: `0x01` starts the vanes oscillating. See [Swing](#swing-0x10) |

### AC Mode Values (Register 0x02)

Results are from our 3000R. The Heat, Fan, preset and Vent rows come from a Velit app capture in which the
power register read OFF, so they show which values the AC accepts, not how it runs in each mode.

| Value | Mode | On our 3000R |
|-------|------|-------|
| `0x01` | Cool | ✅ Works |
| `0x02` | Heat | ❌ Not accepted: it reported Fan (`0x03`) 0.6 s later (one try) |
| `0x03` | Fan Only | ✅ Accepted |
| `0x04` | ECO | ✅ Accepted |
| `0x05` | Sleep | ✅ Accepted |
| `0x06` | Turbo | ✅ Accepted, also sets the fan to 5 |
| `0x07` | Dehumidify | ❔ Not tested; the app never offered it |
| `0x08` | Vent | ❌ No effect: it stayed on Cool (two tries) |

### Swing (0x10)

The 3000R has two vanes on each side of the outlet that oscillate up and down.
The register is a **plain on/off oscillation control — there is no position
command.** The vanes sweep continuously while ON and freeze wherever they
happen to be when you send OFF.

| Value | Meaning |
|-------|---------|
| `0x01` | **ON** — vanes oscillate |
| `0x02` | **OFF** — vanes stop where they are |

> ⚠️ **These were inverted** in this doc and in `velit_ac.h` before 2026-08-03.
> Corrected after hardware testing on a Velit 3000R.

**Positioning the vanes ("jog").** Because OFF freezes them in place, you aim the
vanes by pulsing: send ON, wait, send OFF. **The minimum useful pulse is bounded
by `COMMAND_THROTTLE_MS` (400 ms)** — the AC rejects commands closer together
than that, so an OFF queued sooner than 400 ms after the ON is simply held until
the throttle expires. Effective pulse length is therefore
`max(requested_delay, 400 ms)`.

This also caps how precise a "hold to move, release to stop" control can be:
release is always at least one throttle window (~400 ms of vane travel) behind
the button, so expect some overshoot. A repeated short jog is more predictable
than a hold gesture.

### AC Polling

- 7 registers polled every ~6 seconds
- ~600ms between individual register queries
- Order: 0x01, 0x02, 0x03, 0x04, 0x07, 0x0B, 0x10

---

# Heater Protocol (V1.02)

## Frame Format

**Command (host → device):**
```
+----+-----+-------------------+-------------------+------+---------+-----+
| 55 | LEN | Master Addr (4B)  | Slave Addr (4B)   | FUNC | Data NB | CHK |
+----+-----+-------------------+-------------------+------+---------+-----+
```

**Response (device → host):**
```
+----+-----+-------------------+-------------------+-------+------+---------+--------+
| AA | LEN | Master Addr (4B)  | Slave Addr (4B)   | 53 46 | FUNC | Data NB | CHK 2B |
+----+-----+-------------------+-------------------+-------+------+---------+--------+
                                                      "SF"
```

- **Master Address:** `00 00 00 01` (fixed, device ignores)
- **Slave Address:** `00 00 00 2D` (fixed constant on all Velit heaters)
- **`53 46`:** Manufacturer code "SF" (present in all responses)
- **Data field:** N bytes; single-value commands carry **1 byte**.
- **Checksum (both directions):** 2 bytes, `sum(all preceding bytes) & 0xFFFF`, high byte first.
  Matches JohnFreeborg/velit-hass `_heater_checksum`.
- **Corrected 2026-10-19 (v0.5.0).** Earlier notes said single-value commands need a 2-byte
  `[value, 0x00]` data field and a 1-byte checksum, and that 1-byte data is ignored. That was a
  misdiagnosis: the short frames were missing the checksum **high byte**, and the `0x00` pad
  happened to sit there. For every command we send, the sum is < 256, so old and new frames are
  byte-identical (verified for all 113 command/value pairs). The 7-byte clock sync was the one
  frame the old scheme got wrong (one byte short).

## Heater Function Codes

### Control Commands

| Func | Name | Data | Notes |
|------|------|------|-------|
| `0x00` | Set Mode | `0x01`=Manual, `0x02`=Thermostat | |
| `0x01` | Startup | `0x01`=Manual, `0x02`=Thermostat | Data byte is the work mode; sending `0x01` while in Thermostat switches to Manual |
| `0x02` | Shutdown | `0x00` | Powers off |
| `0x03` | Start Ventilation | `0x00` | Fan only, no combustion. ⚠ **From Standby it does nothing** (fw 3.80, 2026-10-19): acked with payload `01`, state stays 0, fan RPM 0, four tries. velit-hass removed it in April (4c4f642). Untested while the burner runs |
| `0x04` | Stop Ventilation | `0x00` | |
| `0x05` | Start Fuel Prime | `0x00` | 30s auto-stop |
| `0x06` | Stop Fuel Prime | `0x00` | |
| `0x07` | Set Fan Speed | `0x01`-`0x05` | Manual mode only |
| `0x08` | Set Temperature | °F or °C value | Thermostat mode |
| `0x09` | Cleaning Cycle | `0x00` | No manual stop |
| `0x0E` | Auto-Start Config | See below | Timer settings |
| `0x10` | Clock Sync | See below | Sent on connection |

### Query Commands (Polling)

| Func | Name | Data | Response Length |
|------|------|------|----------------|
| `0x0A` | Status Query | `0x00` | 7 bytes |
| `0x0B` | Sensor Query | `0x00` | 13 bytes |
| `0x0F` | Timer Query | `0x00` | Mirrors 0x0E config |
| `0x6A` | Firmware Version | `0x01` | 20-byte reply. Upstream reads bytes 14–15 as version ×100 (`0x0139` = 3.13, one heater). Ours is **3.80** (`01 7C`), but its first reply ~1.5 s after connecting had `FF FF` there (`A4 55 03 00 03 01 01 03 00 BE 00 00 FF FF FF FF 55 5E 00 44`), so the component retries every 30 s until it decodes |

## Status Query Response (0x0A) — 7 bytes

```
[fault] [mode] [gear] [set_temp] [machine_state] [power_W] [pump_freq]
```

| Offset | Field | Notes |
|--------|-------|-------|
| 0 | Fault Code | 0=none, 1-15 (see fault table) |
| 1 | Work Mode | 1=Manual, 2=Thermostat |
| 2 | Current Gear | 1-5 |
| 3 | Set Temperature | Raw value in device unit |
| 4 | Machine State | 0-5 (see state table) |
| 5 | Heater Power | Meaning unconfirmed: constant `0x50` on firmware 3.80, including during burns |
| 6 | Pump Frequency | Divide by 10 for Hz. Always 0 on firmware 3.80 |

## Sensor Query Response (0x0B) — 13 bytes

All 16-bit fields are big-endian. `0xFFFF` = sensor unavailable.

```
[fault] [voltage 2B] [fan_rpm 2B] [inlet 2B] [casing 2B] [outlet 2B] [altitude 2B]
```

| Offset | Field | Conversion |
|--------|-------|------------|
| 0 | Fault Code | Same as 0x0A |
| 1-2 | Supply Voltage | ÷10 for Volts (e.g., 0x0075 = 11.7V) |
| 3-4 | Fan RPM | Direct value. Reads **0 on ECU firmware 3.x**: the ECU measures RPM but writes a hard zero into its telemetry frame (disassembly, 2026-11-30); ECU 6.x publishes it. Whether the timer module relays the 6.x value to BLE is untested |
| 5-6 | Inlet Temp | °F mode: raw - 60 = °F |
| 7-8 | Casing Temp | °F mode: raw - 60 = °F |
| 9-10 | Outlet Temp | °F mode: raw - 60 = °F |
| 11-12 | Altitude | ft or m depending on device unit. Readings above 30000 ft / 9000 m are startup glitches; held at the last value |

°C mode: temperatures are `raw - 50 = °C` (per velit-hass, verified on hardware there).

## Auto-Start Config (0x0E)

```
[HOUR] [MINUTE] [DURATION_min 2B] [ENABLED]
  03      00         00 B4            01
```

- 5 bytes, same layout in the `0x0F` reply. Corrected 2026-12-28: the extra trailing byte in the
  earlier 6-byte note was the checksum's high byte.
- Duration in minutes, high byte first (e.g., `00 B4` = 180 = 3 hours)
- Enabled: `0x01` = on
- Schedules set in the Velit app read back correctly, but we haven't watched one start the heater.

## Clock Sync (0x10)

Sent once at BLE connection to sync the heater's clock. **6 bytes, local time, no
day-of-week**, as the Velit app sends it (capture 2026-10-21: `12 10 39 1a 0a 15` =
18:16:57 2026-10-21). The heater doesn't reply. (Until v0.5.5 we sent a 7th day-of-week byte
and got a 2-byte reply, probably a rejection.)
```
[HH] [MM] [SS] [YY] [MM] [DD]
```

## Fault Codes

| Code | Fault |
|------|-------|
| 0 | No Fault |
| 1 | Ignition Failure |
| 2 | Abnormal Flame Out |
| 3 | Voltage Deviation |
| 4 | Heat Exchanger Temp Anomaly |
| 5 | Ignition Sensor Fault |
| 6 | Outlet Temp Sensor Fault |
| 7 | Fuel Pump Fault |
| 8 | Fan Fault |
| 9 | Inlet Temp Sensor Fault |
| 10 | Glow Plug Fault |
| 11 | Operating Ambient Temp Anomaly |
| 12 | Altitude Out of Range |
| 13 | Fan Blockage Fault |
| 14 | CO Pollution Exceeded |
| 15 | LIN Communication Fault |

## Machine States

| Code | State | Description |
|------|-------|-------------|
| 0 | Standby | Idle |
| 1 | Normal | Combustion active |
| 2 | Cooling Down | Post-shutdown fan cooling |
| 3 | Overtemp Standby | Paused, too hot |
| 4 | Cleaning | Fuel clearing in progress |
| 5 | Clean Complete | Cleaning finished |

## Temperature Encoding

### Set Commands
- **AC:** Direct °F or °C value, range 17-30°C / 63-86°F
- **Heater:** Direct °F or °C value, range 4-37°C / 40-99°F

### Sensor Readings (Heater only)
- **Celsius mode:** `raw - 50 = °C`
- **Fahrenheit mode:** `raw - 60 = °F`

### Unit Detection
Read the current setpoint (AC register `0x03`, heater status byte 3). The ranges don't overlap:
- **AC:** 17-30 → Celsius, 63-86 → Fahrenheit
- **Heater:** 4-37 → Celsius, 40-99 → Fahrenheit
