"""Flight-mode tables for each autopilot."""

from __future__ import annotations

# ArduPilot custom_mode numbers (see ArduCopter/mode.h, ArduPlane/mode.h, Rover/mode.h)
ARDUPILOT_MODES: dict[str, dict[str, int]] = {
    "copter": {
        "STABILIZE": 0, "ACRO": 1, "ALT_HOLD": 2, "AUTO": 3, "GUIDED": 4,
        "LOITER": 5, "RTL": 6, "CIRCLE": 7, "LAND": 9, "POSHOLD": 16,
        "BRAKE": 17, "SMART_RTL": 21,
    },
    "plane": {
        "MANUAL": 0, "CIRCLE": 1, "STABILIZE": 2, "FBWA": 5, "FBWB": 6,
        "CRUISE": 7, "AUTO": 10, "RTL": 11, "LOITER": 12, "GUIDED": 15,
        "QHOVER": 18, "QLOITER": 19, "QLAND": 20, "QRTL": 21,
    },
    "rover": {
        "MANUAL": 0, "ACRO": 1, "STEERING": 3, "HOLD": 4, "LOITER": 5,
        "AUTO": 10, "RTL": 11, "SMART_RTL": 12, "GUIDED": 15,
    },
}

# PX4 modes a module can request via vehicle_command.
PX4_MODES = {"RTL", "LAND", "LOITER", "HOLD"}

VEHICLES = tuple(ARDUPILOT_MODES)
