"""Catalog of vehicle signals that conditions may reference.

Each signal is autopilot-neutral in the spec; every backend knows how to read
it (and how to tell when it is unavailable) on its own stack.
"""

from __future__ import annotations

from dataclasses import dataclass

NUMBER = "number"
BOOL = "bool"

RC_CHANNELS = 16


@dataclass(frozen=True)
class Signal:
    key: str
    type: str
    unit: str
    description: str
    indexed: bool = False  # e.g. rc.ch[7]
    analog: bool = True  # noisy measurement: debounce recommended


SIGNALS: dict[str, Signal] = {
    s.key: s
    for s in [
        Signal("battery.voltage", NUMBER, "V", "Primary battery voltage"),
        Signal("battery.current_a", NUMBER, "A", "Primary battery current draw"),
        Signal("battery.remaining_pct", NUMBER, "%", "Primary battery remaining capacity (0-100)"),
        Signal("position.alt_rel_m", NUMBER, "m", "Altitude above home (positive up)"),
        Signal("home.distance_m", NUMBER, "m", "Horizontal distance from home"),
        Signal("velocity.groundspeed_mps", NUMBER, "m/s", "Horizontal ground speed"),
        Signal("gps.fix_type", NUMBER, "", "GPS fix: 0-1 none, 2 2D, 3 3D, 4 DGPS, 5 RTK float, 6 RTK fixed", analog=False),
        Signal("gps.num_sats", NUMBER, "", "Satellites used by primary GPS"),
        Signal("vehicle.armed", BOOL, "", "True when motors are armed", analog=False),
        Signal("vehicle.in_air", BOOL, "", "True when the vehicle is (likely) flying", analog=False),
        Signal("rc.ch", NUMBER, "us", f"RC input PWM, channels 1-{RC_CHANNELS}: rc.ch[7]", indexed=True, analog=False),
    ]
}


def signal_id(key: str, index: int | None) -> str:
    """Identifier-safe name for a signal instance, e.g. rc_ch_7."""
    base = key.replace(".", "_")
    return f"{base}_{index}" if index is not None else base
