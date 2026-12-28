# Velit hardware findings for velit-hass

December 28, 2026. For John Freeborg and the velit-hass contributors.

Your integration and protocol work gave us a big head start, and we check our own project against it regularly. Thank
you. Here is what we've learned from running the hardware, in case it helps with features you couldn't test.

We haven't run velit-hass itself. These results come from our own ESPHome component,
[velit-ble](https://github.com/dwestcott/velit-ble), which uses the same service, frames and command codes, and from
Bluetooth captures of the Velit iPhone app.

**Hardware:** Velit 3000R AC (48 V) and 4000P diesel heater (firmware 3.80), both set to °F.

## Most useful to you

| # | Finding | Why it matters |
|---|---|---|
| 1 | **AC swing works on the 3000R** | It was removed in PR #47 and from the README on 12/28. Your original values were right |
| 2 | **Heat and Vent don't take effect on the 3000R** | Supports your decision to remove them |
| 3 | **The heater's auto-start schedule can be read and written** (`0x0E` / `0x0F`) | Not in velit-hass today. Byte layout below |
| 4 | **The firmware query can answer `FFFF` just after connecting** | From reading your code, this would show as version 655.35 and stay cached until a reload |
| 5 | **Cooldown takes about 5 minutes on ours** | The README says about 3 |

How we know, used in the tables below:

- **Seen:** we watched the hardware do it.
- **Reported:** the device's own replies show it.
- **Not tested:** we have no result either way.

## Air conditioner (3000R)

| Function | Code | Result | How we know |
|---|---|---|---|
| Swing on | `0x10` = `01` | Vanes sweep up and down | Seen, and reported back as `01` |
| Swing off | `0x10` = `02` | Vanes stop where they are | Seen, and reported back as `02` |
| Power, Cool | `0x01`, `0x02` = `01` | Work. In daily use through the summer | Seen |
| Fan only | `0x02` = `03` | Accepted, reports `03` | Reported |
| Eco, Sleep, Turbo | `0x02` = `04`, `05`, `06` | Accepted, each reports its own value. Turbo also moves the fan to 5 | Reported |
| Heat | `0x02` = `02` | **Not accepted.** It reported Fan (`03`) instead, 0.6 s later | Reported, one try |
| Vent | `0x02` = `08` | **No effect.** It stayed on Cool (`01`) | Reported, two tries |
| Dry | `0x02` = `07` | Not tested. The app never offered it | |

The Heat, Vent, Fan and preset results come from an app capture in which the AC's power register read Off. They show
which values the AC accepts, not how it runs in each mode.

### Swing details

- Swing is on/off only. There is no position command.
- `01` is on and `02` is off, the reverse of the power register (`01` off, `02` on). We had it backwards ourselves until
  we watched the vanes.
- To aim the vanes, turn swing on, wait, then turn it off. With the 400 ms gap between commands, about 400 ms is the
  shortest useful pulse. We default to 600 ms.
- The 3000R remote's louver button is marked N/A in the manual, which may be why Velit says swing isn't supported. The
  Velit app does control it, as the owner in issue #59 also reported.

### Your open questions in TESTING.md

- **Are Fan (`03`) and Vent (`08`) different?** On our 3000R, Fan is accepted and Vent is ignored.
- **What does the fault query (`0x0B`) return normally?** One byte, `00`, in all 70 replies we captured. We've never seen
  an AC fault, so we can't add any codes.
- **What does the inlet query (`0x07`) return?** One byte in whole °C, even with the panel in °F. We captured `0F` (15 °C)
  and `11` (17 °C). The setpoint does follow the panel unit: 68 °F reads as `44`.

## Heater (4000P, firmware 3.80)

| Function | Code | Result | How we know |
|---|---|---|---|
| Start, stop, levels 1–5, setpoint, Manual/Thermostat | `0x00`–`0x02`, `0x07`, `0x08` | All work | Seen or reported |
| Fuel prime | `0x05` / `0x06` | Works | Seen |
| Auto-start schedule | `0x0E` write, `0x0F` read | Settings are stored and read back | Reported |
| Clock sync | `0x10` | Sets the panel clock | Seen |
| Ventilation | `0x03` | **No effect from Standby.** Acknowledged with `01`, but the state stayed Standby. Four tries | Reported |
| Ventilation while burning | `0x03` | Not tested | |
| Cleaning cycle | `0x09` | Not tested | |

The ventilation result matches what Velit told you. The app and the wired panel have no fan-only control either.

### Auto-start schedule

The data is 5 bytes, the same for the `0x0E` write and the `0x0F` reply:

| Byte | Meaning | Example `03 00 00 B4 01` |
|---|---|---|
| 0 | Start hour | 03 |
| 1 | Start minute | 00 |
| 2–3 | Run time in minutes, high byte first | 180 |
| 4 | Enabled, `01` = on | On |

- Read it by sending `0x0F` with data `00`.
- The factory-looking value `00 00 00 3C 00` (midnight, 60 minutes, off) matched the panel's screen.
- A schedule set in one app session was still there in a later one.
- **Not tested:** we haven't watched a schedule start the heater.

### Clock sync

The app sends 6 bytes in local time: hour, minute, second, year (two digits), month, day. For example,
`12 10 39 1A 0A 15` is 18:16:57 on 2026-10-21. There is no day-of-week byte. The heater sends no reply, so don't wait for
one. The schedule presumably depends on this clock.

### Thermostat behavior

From three thermostat runs on 12/24, using the heater's own whole-degree inlet reading:

| Setpoint | Burner stopped at | Burner restarted at |
|---|---|---|
| 70 °F | 71 °F | (switched to Manual first) |
| 72 °F | 73 °F | 69 °F |
| 74 °F | 75 °F | 71 °F |

- It stops 1° above the setpoint and restarts 3° below. The manual also gives 3° for the restart.
- After stopping it goes to Cooling Down (2), then Overtemp Standby (3), not Standby (0).
- Switching from Thermostat to Manual during Overtemp Standby relit the burner straight away. It was already 2° above
  the setpoint. That could surprise someone who only meant to change modes.
- Five cooldowns took between 4 min 40 s and 5 min 30 s.

### Sensor values

- **Casing and outlet temperature are worth showing.** You already decode both. Casing is the best sign of a real flame:
  about 203 °F at level 3 and 220–237 °F at level 5 in a normal burn. State 1 (Normal) appears as soon as the heater
  starts, well before it lights.
- **Fan RPM is always 0** on 3.80, including during burns. The power byte is a constant `50` hex and pump frequency is
  always 0. Dropping those was the right call for this firmware.
- **Readings before the first run after a power cut can be placeholders.** Until the heater
  has run once, ours can report about 6.8 V and 10 °F temperatures that aren't real. We blank readings while the voltage
  shows under 9 V.

### Firmware query

About 1.5 seconds after connecting, our heater answered `0x6A` with `FF FF` in the version bytes. A later query returned
the real version (`01 7C` = 3.80). velit-hass converts whatever it gets and then stops asking, so an early `FF FF` would
stick as 655.35. Treating `FF FF` as "not ready" and asking again later fixes it. We retry every 30 seconds.

### Faults and Error 16

- Fault codes 1, 7 and 10 have all come through over Bluetooth, matching your table. Our code 7 (fuel pump) was air in the
  fuel line, and a power reset plus a prime cleared it.
- We haven't seen Error 16 on 3.80. In ten days of history in October, the inlet reading never froze the way you describe.

## If your users have ESP32-C6 Bluetooth proxies

Some ESP32-C6 chips have a hardware fault that makes their main clock jump backward by minutes to hours
([esp-idf #19036](https://github.com/espressif/esp-idf/issues/19036)). The board stays connected but stops reporting. Ours
froze for 21 to 48 minutes at a time and hid a running heater from Home Assistant. A proxy can show it as missing data or
unexplained restarts.

Setting `output_power: 15dB` under `wifi:` in ESPHome has stopped it for several people in that thread. We made the same
change on 12/27 and are still watching it.

## Questions we'd like to compare

- Has anyone seen fan RPM or pump frequency change from 0 on 6.x heater firmware?
- Has anyone tried AC codes `0x08` (outlet temperature), `0x12` (supply voltage), `0x0A` (display) or `0x1C` (light) on a
  Velit-branded unit? PR #55 used them on a related Kingtec AC. We haven't tried them yet.

Happy to run a specific test on the 3000R or the 4000P if it would settle something. Thanks again to everyone who has
contributed.
