# uavgen

Generate autopilot code for UAVs from a short, autopilot-neutral YAML spec.

You describe **what** the vehicle should do: conditions on vehicle signals, how long each condition must hold, and which actions to take. `uavgen` checks the spec for mistakes and safety problems, then writes the code for your stack:

| Target | Output | Install |
|---|---|---|
| `ardupilot-lua` | `<name>.lua` scripting applet | Copy to `APM/scripts/`, set `SCR_ENABLE=1`, reboot. No firmware build. |
| `px4-module` | `src/modules/<name>/` C++ work-queue module (`.cpp/.hpp`, `CMakeLists.txt`, `Kconfig`, params) | Copy into your PX4 tree, enable `CONFIG_MODULES_<NAME>=y` in your board config, build, then `<name> start`. |

## Quick start

```bash
pip install -e .            # Python 3.10+
uavgen signals              # what conditions and actions you can use
uavgen new my_behaviour     # starter spec
uavgen validate examples/battery_rtl.yaml
uavgen generate examples/battery_rtl.yaml -t ardupilot-lua -o build
uavgen generate examples/battery_rtl.yaml -t px4-module   -o build
```

## Spec

```yaml
name: battery_rtl
description: Return home when the battery runs low, land if it becomes critical.
vehicle: copter            # copter | plane | rover (ArduPilot mode numbers)
rate_hz: 2                 # how often rules are evaluated
param_prefix: BRTL_        # params become BRTL_LOW_V etc., tunable from the GCS

params:
  - {name: LOW_V,  default: 14.4, min: 9, max: 52, description: Voltage that triggers RTL}
  - {name: CRIT_V, default: 13.6, min: 9, max: 52, description: Voltage that triggers LAND}

rules:
  - name: low_battery
    when: vehicle.armed and vehicle.in_air and param.CRIT_V <= battery.voltage < param.LOW_V
    for_s: 5               # condition must hold 5 s (debounce)
    do:
      - set_mode: RTL
      - message: "Battery low, returning home"
        severity: warning
  - name: critical_battery
    when: vehicle.in_air and battery.voltage < param.CRIT_V
    for_s: 3
    once: true             # never re-fire this flight
    do:
      - set_mode: LAND
```

**Conditions** use signals (`battery.voltage`, `battery.current_a`, `battery.remaining_pct`, `position.alt_rel_m`, `home.distance_m`, `velocity.groundspeed_mps`, `gps.fix_type`, `gps.num_sats`, `vehicle.armed`, `vehicle.in_air`, `rc.ch[1..16]`), `param.NAME`, numbers, comparisons (chains like `1 < x < 5` work), `and`/`or`/`not` and `+ - * /`. Nothing else is accepted: no calls or names, so a spec cannot inject code.

**Actions:** `set_mode`, `message` (+ `severity: info|warning|critical`), `set_servo: {channel, pwm, timeout_ms}` (ArduPilot), `set_relay: {relay, on}` (ArduPilot), `disarm` (requires `allow_dangerous: true`).

**Rule semantics:** a rule fires once when its condition has held for `for_s` seconds, and re-arms when the condition goes false (or never, with `once: true`). If any signal a rule uses is unavailable (no battery monitor, no home, RC lost, stale uORB data), the condition counts as false, so missing data never triggers an action.

## Safety checks

Errors (generation stops): unknown signals or params, type errors, param names over the 16-character autopilot limit, defaults outside min/max, modes the vehicle doesn't have (e.g. `LAND` on ArduPlane), actions the target can't do, and dangerous actions without `allow_dangerous`.

Warnings: measured signals without a debounce, `disarm` without a `vehicle.in_air` check, and GCS messages longer than 50 characters.

The generated code is a starting point, not a certified flight system. **Test every generated behaviour in SITL** (ArduPilot `sim_vehicle.py` or PX4 `make px4_sitl`) before it flies.

## How it's tested

`pytest` (install with `pip install -e .[test]`):

- **ArduPilot:** each generated script runs in a real Lua 5.4 interpreter against a mock of the ArduPilot scripting API (`tests/ardupilot_mock.py`), covering debounce timing, re-arming, live parameter changes, unhealthy sensors and runtime errors.
- **PX4:** each generated module is compiled with `g++ -Wall -Wextra -Werror` against stub PX4 headers (`tests/px4_stubs/`) that mirror the real topic fields and APIs. This catches wrong field names and syntax errors, but a build in a real PX4 tree is still the final check.

## Layout

```
src/uavgen/
  spec.py             spec loading, validation, safety lint
  expr.py             condition language (safe parser, type checker, emitter)
  signals.py, modes.py
  backends/ardupilot_lua.py, backends/px4_module.py
  cli.py
examples/             battery_rtl, geofence_lite, payload_drop
tests/
```

Adding a signal means adding it to `signals.py` and a reader in each backend; adding an autopilot means writing one more module in `backends/`.
