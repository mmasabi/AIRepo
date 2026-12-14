from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

from uavgen import expr
from uavgen.cli import main
from uavgen.generate import generate
from uavgen.spec import SpecError, load_spec, parse_spec

from ardupilot_mock import Sim

ROOT = Path(__file__).resolve().parent.parent
EXAMPLES = sorted((ROOT / "examples").glob("*.yaml"))
STUBS = Path(__file__).resolve().parent / "px4_stubs"

COPTER_RTL, COPTER_LAND = 6, 9


def spec_of(**overrides):
    base = {
        "name": "t_spec",
        "param_prefix": "TS_",
        "params": [{"name": "LIM", "default": 10}],
        "rules": [{"name": "r", "when": "home.distance_m > param.LIM", "for_s": 1, "do": [{"set_mode": "RTL"}]}],
    }
    base.update(overrides)
    return parse_spec(base)


def lua_for(path_or_spec):
    spec = load_spec(path_or_spec) if isinstance(path_or_spec, Path) else path_or_spec
    return generate(spec, "ardupilot-lua")[f"{spec.name}.lua"]


# ---------------------------------------------------------------- expressions

@pytest.mark.parametrize("text", [
    "battery.voltage < 14",
    "vehicle.armed and not vehicle.in_air",
    "rc.ch[7] > 1800 or gps.num_sats >= param.LIM * 2 - 1",
    "1 < home.distance_m < 50",
    "vehicle.armed == True",
])
def test_expr_accepts(text):
    expr.parse(text, {"LIM"})


@pytest.mark.parametrize("text,msg", [
    ("os.system('rm')", "function calls are not allowed"),
    ("__import__('os')", "function calls are not allowed"),
    ("battery.__class__ < 1", "unknown signal"),
    ("battery.voltage", "must be true/false"),
    ("battery.voltagee < 1", "unknown signal"),
    ("param.NOPE > 1", "unknown parameter"),
    ("rc.ch > 1500", "channel number"),
    ("rc.ch[99] > 1500", "out of range"),
    ("vehicle.armed < 1", "cannot compare"),
    ("battery.voltage and vehicle.armed", "true/false operands"),
    ("battery.voltage ** 2 > 1", "unsupported operator"),
    ("'abc' == 'abc'", "unsupported literal"),
])
def test_expr_rejects(text, msg):
    with pytest.raises(expr.ExprError, match=msg):
        expr.parse(text, {"LIM"})


# ---------------------------------------------------------------- spec checks

def test_examples_validate():
    assert EXAMPLES
    for path in EXAMPLES:
        load_spec(path)


def test_param_name_too_long():
    with pytest.raises(SpecError, match="autopilots allow 16"):
        spec_of(params=[{"name": "MUCH_TOO_LONG_NAME", "default": 1}])


def test_default_outside_range():
    with pytest.raises(SpecError, match="outside min/max"):
        spec_of(params=[{"name": "LIM", "default": 500, "max": 100}])


def test_disarm_needs_allow_dangerous():
    rules = [{"name": "d", "when": "not vehicle.in_air", "do": [{"disarm": True}]}]
    with pytest.raises(SpecError, match="allow_dangerous"):
        spec_of(rules=rules)
    assert spec_of(rules=rules, allow_dangerous=True)


def test_warns_on_undebounced_measurement():
    s = spec_of(rules=[{"name": "r", "when": "battery.voltage < 3", "do": [{"set_mode": "LAND"}]}])
    assert any("debounce" in w for w in s.warnings)


def test_mode_must_exist_for_vehicle():
    s = spec_of(vehicle="plane", rules=[{"name": "r", "when": "vehicle.armed", "do": [{"set_mode": "LAND"}]}])
    with pytest.raises(SpecError, match="no LAND mode"):
        generate(s, "ardupilot-lua")


def test_px4_rejects_servo():
    s = spec_of(rules=[{"name": "r", "when": "vehicle.armed", "do": [{"set_servo": {"channel": 9, "pwm": 1500}}]}])
    with pytest.raises(SpecError, match="only supported on ardupilot-lua"):
        generate(s, "px4-module")


def test_string_escaping():
    s = spec_of(rules=[{"name": "r", "when": "vehicle.armed", "do": [{"message": 'say "hi" 100%\\'}]}])
    lua = lua_for(s)
    assert r'"say \"hi\" 100%\\"' in lua
    cpp = generate(s, "px4-module")["t_spec/t_spec.cpp"]
    assert r'"say \"hi\" 100%%\\"' in cpp


# ---------------------------------------------------------------- ArduPilot behaviour

def test_battery_rtl_behaviour():
    sim = Sim(lua_for(ROOT / "examples/battery_rtl.yaml"))
    sim.step(1)
    assert "battery_rtl loaded" in sim.texts
    assert sim.param("BRTL_LOW_V") == pytest.approx(14.4)

    sim.set(armed=True, flying=True, voltage=14.0)  # low, not critical
    sim.step(4.0)
    assert sim.modes == []  # still inside the 5 s debounce
    sim.step(1.6)
    assert sim.modes == [COPTER_RTL]
    sim.step(10)
    assert sim.modes == [COPTER_RTL]  # fires once per episode

    sim.set(voltage=15.0)  # recovers, re-arms
    sim.step(1)
    sim.set(voltage=14.0)
    sim.step(6)
    assert sim.modes == [COPTER_RTL, COPTER_RTL]

    sim.set(voltage=13.0)  # critical
    sim.step(3.6)
    assert sim.modes[-1] == COPTER_LAND
    assert "Battery critical, landing now" in sim.texts


def test_ignores_battery_when_monitor_unhealthy():
    sim = Sim(lua_for(ROOT / "examples/battery_rtl.yaml"))
    sim.set(armed=True, flying=True, voltage=0.0, battery_healthy=False)
    sim.step(20)
    assert sim.modes == []


def test_params_are_live():
    sim = Sim(lua_for(ROOT / "examples/geofence_lite.yaml"))
    sim.set(armed=True, flying=True, home_dist=250.0)
    sim.step(3)
    assert COPTER_RTL not in sim.modes
    sim.set_param("GFL_RADIUS", 200.0)  # tighten fence in flight
    sim.step(1.5)
    assert sim.modes == [COPTER_RTL]


def test_geofence_altitude_and_gps():
    sim = Sim(lua_for(ROOT / "examples/geofence_lite.yaml"))
    sim.step(1)  # script start-up delay
    sim.set(armed=True, flying=True, alt_down=-130.0)  # 130 m up
    sim.step(0.9)
    assert sim.modes == []  # 1 s debounce
    sim.step(0.3)
    assert sim.modes == [COPTER_RTL]
    sim.set(sats=4)
    sim.step(3.5)
    assert "GPS degraded" in sim.texts


def test_payload_drop_servo():
    sim = Sim(lua_for(ROOT / "examples/payload_drop.yaml"))
    sim.set(armed=True, flying=True, alt_down=-2.0)
    sim.set_rc(8, 1900)
    sim.step(1)
    assert sim.servos == []  # too low
    sim.set(alt_down=-10.0)
    sim.step(1)
    assert sim.servos == [(8, 1900)]  # SERVO9 is 0-based channel 8
    sim.set_rc(8, 1000)
    sim.step(0.5)
    assert sim.servos[-1] == (8, 1100)


def test_runtime_error_is_reported_not_fatal():
    sim = Sim(lua_for(ROOT / "examples/battery_rtl.yaml"))
    sim.lua.execute("function battery:voltage(i) error('sensor exploded') end")
    sim.set(armed=True, flying=True)
    sim.step(3)
    assert any("sensor exploded" in t for t in sim.texts)
    assert sim.delay == 1000  # kept running, slowed down


def test_rc_missing_does_not_trigger():
    sim = Sim(lua_for(ROOT / "examples/payload_drop.yaml"))
    sim.set(armed=True, flying=True, alt_down=-10.0)
    sim.step(2)  # rc.ch[8] reads 0 -> treated as unavailable
    assert sim.servos == []


# ---------------------------------------------------------------- PX4 compile check

@pytest.mark.skipif(shutil.which("g++") is None, reason="g++ not installed")
@pytest.mark.parametrize("path", [p for p in EXAMPLES if "payload" not in p.name], ids=lambda p: p.stem)
def test_px4_module_compiles(path, tmp_path):
    spec = load_spec(path)
    files = generate(spec, "px4-module")
    for rel, content in files.items():
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_text(content)
    enum = ", ".join(p.full_name for p in spec.params)
    (tmp_path / "px4_parameters_stub.h").write_text(
        f"#pragma once\nnamespace px4 {{ enum class params {{ {enum} }}; }}\n")
    mod = tmp_path / spec.name
    cmd = ["g++", "-std=c++17", "-fsyntax-only", "-Wall", "-Wextra", "-Werror", "-Wno-unused-parameter",
           f"-I{STUBS}", f"-I{tmp_path}", str(mod / f"{spec.name}.cpp")]
    r = subprocess.run(cmd, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    params_c = mod / f"{spec.name}_params.c"
    r = subprocess.run(["gcc", "-fsyntax-only", "-include", str(STUBS / "parameters/param_stub.h"),
                        "-x", "c", str(params_c)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


# ---------------------------------------------------------------- CLI

def test_cli_generate_and_new(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    assert main(["new", "my_behaviour"]) == 0
    data = yaml.safe_load(Path("my_behaviour.yaml").read_text())
    assert data["name"] == "my_behaviour"
    assert main(["validate", "my_behaviour.yaml"]) == 0
    assert main(["generate", "my_behaviour.yaml", "-t", "ardupilot-lua", "-o", "out"]) == 0
    assert main(["generate", "my_behaviour.yaml", "-t", "px4-module", "-o", "out"]) == 0
    assert (tmp_path / "out/my_behaviour.lua").exists()
    assert (tmp_path / "out/my_behaviour/my_behaviour.cpp").exists()
    Sim((tmp_path / "out/my_behaviour.lua").read_text()).step(2)


def test_cli_reports_errors(tmp_path, capsys):
    bad = tmp_path / "bad.yaml"
    bad.write_text("name: x_bad\nrules:\n  - when: battery.volts < 1\n    do: [{set_mode: RTL}]\n")
    assert main(["validate", str(bad)]) == 1
    assert "unknown signal 'battery.volts'" in capsys.readouterr().err
