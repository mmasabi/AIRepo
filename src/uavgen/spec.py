"""Behaviour spec: loading, validation and safety lint.

A spec is autopilot-neutral YAML. ``load_spec`` turns it into a checked
``Spec`` object; ``check_target`` adds the checks that depend on which
autopilot you generate for. Errors stop generation; warnings are printed.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from . import expr
from .modes import ARDUPILOT_MODES, PX4_MODES, VEHICLES
from .signals import SIGNALS

TARGETS = ("ardupilot-lua", "px4-module")
SEVERITIES = ("info", "warning", "critical")
PARAM_NAME_MAX = 16  # both ArduPilot and PX4 limit parameter names to 16 chars
STATUSTEXT_MAX = 50  # MAVLink STATUSTEXT payload
DANGEROUS_ACTIONS = {"disarm"}

_NAME_RE = re.compile(r"^[a-z][a-z0-9_]{1,30}$")
_PARAM_RE = re.compile(r"^[A-Z][A-Z0-9_]*$")


class SpecError(ValueError):
    def __init__(self, errors: list[str]):
        self.errors = errors
        super().__init__("\n".join(errors))


@dataclass
class Param:
    name: str  # without prefix
    default: float
    description: str = ""
    min: float | None = None
    max: float | None = None
    full_name: str = ""


@dataclass
class Action:
    kind: str  # set_mode | message | set_servo | set_relay | disarm
    mode: str = ""
    text: str = ""
    severity: str = "info"
    channel: int = 0
    pwm: int = 0
    timeout_ms: int = 0
    relay: int = 0
    on: bool = True


@dataclass
class Rule:
    name: str
    when: str
    condition: expr.Node
    actions: list[Action]
    for_s: float = 0.0
    once: bool = False


@dataclass
class Spec:
    name: str
    description: str
    vehicle: str
    rate_hz: float
    param_prefix: str
    param_table_key: int
    params: list[Param]
    rules: list[Rule]
    allow_dangerous: bool = False
    target: str | None = None
    warnings: list[str] = field(default_factory=list)

    @property
    def class_name(self) -> str:
        return "".join(p.capitalize() for p in self.name.split("_"))

    def signals_used(self) -> list[expr.SignalRef]:
        seen: dict[str, expr.SignalRef] = {}
        for r in self.rules:
            for s in expr.signals_used(r.condition):
                seen.setdefault(s.id, s)
        return list(seen.values())


def load_spec(path: str | Path) -> Spec:
    data = yaml.safe_load(Path(path).read_text())
    return parse_spec(data)


def parse_spec(data: Any) -> Spec:
    errors: list[str] = []
    warnings: list[str] = []
    if not isinstance(data, dict):
        raise SpecError(["spec must be a YAML mapping"])

    known = {"name", "description", "vehicle", "rate_hz", "param_prefix", "param_table_key",
             "params", "rules", "allow_dangerous", "target"}
    for k in data:
        if k not in known:
            errors.append(f"unknown top-level key {k!r}")

    name = str(data.get("name", ""))
    if not _NAME_RE.match(name):
        errors.append("name must be snake_case, 2-31 chars, starting with a letter (e.g. battery_rtl)")

    vehicle = str(data.get("vehicle", "copter")).lower()
    if vehicle not in VEHICLES:
        errors.append(f"vehicle must be one of {', '.join(VEHICLES)}")

    target = data.get("target")
    if target is not None and target not in TARGETS:
        errors.append(f"target must be one of {', '.join(TARGETS)}")

    rate_hz = _num(data.get("rate_hz", 2), "rate_hz", errors)
    if rate_hz is not None and not 0.1 <= rate_hz <= 50:
        errors.append("rate_hz must be between 0.1 and 50")

    default_prefix = ("".join(w[0] for w in name.split("_") if w).upper()[:4] or "UG") + "_"
    prefix = str(data.get("param_prefix", default_prefix))
    if not _PARAM_RE.match(prefix) or not prefix.endswith("_") or len(prefix) > 8:
        errors.append("param_prefix must be UPPER_CASE, end with '_', max 8 chars (e.g. BRTL_)")

    default_key = 10 + int(hashlib.sha1(name.encode()).hexdigest(), 16) % 190
    table_key = data.get("param_table_key", default_key)
    if not isinstance(table_key, int) or not 1 <= table_key <= 200:
        errors.append("param_table_key must be a whole number 1-200 (unique among your Lua scripts)")

    # --- params
    params: list[Param] = []
    for i, p in enumerate(data.get("params") or []):
        where = f"params[{i}]"
        if not isinstance(p, dict) or "name" not in p or "default" not in p:
            errors.append(f"{where}: needs name and default")
            continue
        pname = str(p["name"])
        full = prefix + pname
        if not _PARAM_RE.match(pname):
            errors.append(f"{where}: name {pname!r} must be UPPER_CASE")
        if len(full) > PARAM_NAME_MAX:
            errors.append(f"{where}: {full} is {len(full)} chars; autopilots allow {PARAM_NAME_MAX}")
        default = _num(p["default"], f"{where}.default", errors)
        lo = _num(p.get("min"), f"{where}.min", errors) if "min" in p else None
        hi = _num(p.get("max"), f"{where}.max", errors) if "max" in p else None
        if default is not None:
            if lo is not None and default < lo or hi is not None and default > hi:
                errors.append(f"{where}: default {default} is outside min/max")
        if any(x.name == pname for x in params):
            errors.append(f"{where}: duplicate parameter {pname}")
        params.append(Param(pname, default or 0.0, str(p.get("description", "")), lo, hi, full))
    param_names = {p.name for p in params}

    # --- rules
    rules: list[Rule] = []
    raw_rules = data.get("rules") or []
    if not raw_rules:
        errors.append("spec needs at least one rule")
    for i, r in enumerate(raw_rules):
        where = f"rules[{i}]"
        if not isinstance(r, dict):
            errors.append(f"{where}: must be a mapping")
            continue
        rname = str(r.get("name", f"rule_{i + 1}"))
        when = r.get("when")
        if not isinstance(when, str) or not when.strip():
            errors.append(f"{where} ({rname}): needs a `when:` condition")
            continue
        try:
            cond = expr.parse(when, param_names)
        except expr.ExprError as e:
            errors.append(f"{where} ({rname}): {e}")
            continue
        for_s = _num(r.get("for_s", 0), f"{where}.for_s", errors) or 0.0
        if for_s < 0:
            errors.append(f"{where}.for_s must be >= 0")
        actions = _parse_actions(r.get("do"), f"{where} ({rname})", errors)
        if not actions:
            errors.append(f"{where} ({rname}): needs at least one action under `do:`")
        rules.append(Rule(rname, when.strip(), cond, actions, for_s, bool(r.get("once", False))))

    allow_dangerous = bool(data.get("allow_dangerous", False))

    # --- safety lint
    for rule in rules:
        used = expr.signals_used(rule.condition)
        if rule.for_s == 0 and any(SIGNALS[s.key].analog for s in used):
            warnings.append(f"rule {rule.name}: measured signals are noisy; consider for_s: 1 or more to debounce")
        for a in rule.actions:
            if a.kind in DANGEROUS_ACTIONS and not allow_dangerous:
                errors.append(f"rule {rule.name}: `{a.kind}` is dangerous; set allow_dangerous: true to permit it")
            if a.kind == "disarm" and not any(s.key == "vehicle.in_air" for s in used):
                warnings.append(f"rule {rule.name}: disarm without checking vehicle.in_air can drop the vehicle")
            if a.kind == "message" and len(a.text) > STATUSTEXT_MAX:
                warnings.append(f"rule {rule.name}: message is over {STATUSTEXT_MAX} chars and will be cut off")
    names = [r.name for r in rules]
    for dup in {n for n in names if names.count(n) > 1}:
        errors.append(f"duplicate rule name {dup}")

    if errors:
        raise SpecError(errors)

    return Spec(name, str(data.get("description", "")).strip(), vehicle, float(rate_hz), prefix,
                table_key, params, rules, allow_dangerous, target, warnings)


def _parse_actions(raw: Any, where: str, errors: list[str]) -> list[Action]:
    out: list[Action] = []
    if not isinstance(raw, list):
        return out
    for j, a in enumerate(raw):
        w = f"{where} do[{j}]"
        if not isinstance(a, dict):
            errors.append(f"{w}: each action must be a mapping, e.g. - set_mode: RTL")
            continue
        if "set_mode" in a:
            out.append(Action("set_mode", mode=str(a["set_mode"]).upper()))
        elif "message" in a:
            sev = str(a.get("severity", "info")).lower()
            if sev not in SEVERITIES:
                errors.append(f"{w}: severity must be one of {', '.join(SEVERITIES)}")
            out.append(Action("message", text=str(a["message"]), severity=sev))
        elif "set_servo" in a:
            s = a["set_servo"] if isinstance(a["set_servo"], dict) else {}
            ch, pwm = s.get("channel"), s.get("pwm")
            if not (isinstance(ch, int) and 1 <= ch <= 32):
                errors.append(f"{w}: set_servo.channel must be 1-32")
                continue
            if not (isinstance(pwm, int) and 800 <= pwm <= 2200):
                errors.append(f"{w}: set_servo.pwm must be 800-2200")
                continue
            out.append(Action("set_servo", channel=ch, pwm=pwm, timeout_ms=int(s.get("timeout_ms", 0))))
        elif "set_relay" in a:
            s = a["set_relay"] if isinstance(a["set_relay"], dict) else {}
            relay = s.get("relay")
            if not (isinstance(relay, int) and 0 <= relay <= 15):
                errors.append(f"{w}: set_relay.relay must be 0-15")
                continue
            out.append(Action("set_relay", relay=relay, on=bool(s.get("on", True))))
        elif "disarm" in a:
            out.append(Action("disarm"))
        else:
            errors.append(f"{w}: unknown action {list(a)}; use set_mode, message, set_servo, set_relay or disarm")
    return out


def check_target(spec: Spec, target: str) -> list[str]:
    """Errors that only apply to one autopilot. Empty list means OK."""
    errors = []
    for rule in spec.rules:
        for a in rule.actions:
            if target == "ardupilot-lua" and a.kind == "set_mode":
                modes = ARDUPILOT_MODES[spec.vehicle]
                if a.mode not in modes:
                    errors.append(f"rule {rule.name}: ArduPilot {spec.vehicle} has no {a.mode} mode "
                                  f"(available: {', '.join(modes)})")
            if target == "px4-module":
                if a.kind == "set_mode" and a.mode not in PX4_MODES:
                    errors.append(f"rule {rule.name}: PX4 module can request {', '.join(sorted(PX4_MODES))}, not {a.mode}")
                if a.kind in ("set_servo", "set_relay"):
                    errors.append(f"rule {rule.name}: {a.kind} is only supported on ardupilot-lua")
    return errors


def _num(v: Any, where: str, errors: list[str]) -> float | None:
    if v is None:
        return None
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        errors.append(f"{where} must be a number")
        return None
    return float(v)
