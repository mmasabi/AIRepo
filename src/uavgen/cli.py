"""Command-line interface: uavgen validate | generate | signals | new."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .backends import BACKENDS
from .generate import generate, write_files
from .modes import ARDUPILOT_MODES, PX4_MODES
from .signals import SIGNALS
from .spec import SpecError, check_target, load_spec

TEMPLATE = """\
# uavgen behaviour spec. Generate with:
#   uavgen generate {name}.yaml --target ardupilot-lua   (or px4-module)
name: {name}
description: Describe what this behaviour does.
vehicle: copter          # copter | plane | rover (sets ArduPilot mode numbers)
rate_hz: 2               # how often rules are evaluated
param_prefix: {prefix}

params:
  - name: THRESH
    default: 10.0
    min: 0
    max: 100
    description: Example threshold

rules:
  - name: example
    when: vehicle.armed and home.distance_m > param.THRESH
    for_s: 2             # condition must hold this long before acting
    do:
      - message: "{name}: threshold reached"
        severity: warning
"""


def _report_warnings(spec) -> None:
    for w in spec.warnings:
        print(f"warning: {w}", file=sys.stderr)


def cmd_validate(args) -> int:
    spec = load_spec(args.spec)
    _report_warnings(spec)
    chosen = args.target or spec.target
    targets = [chosen] if chosen else list(BACKENDS)
    ok = True
    for t in targets:
        errs = check_target(spec, t)
        if errs:
            ok = False
            for e in errs:
                print(f"error [{t}]: {e}", file=sys.stderr)
        else:
            print(f"ok [{t}]")
    return 0 if ok else 1


def cmd_generate(args) -> int:
    spec = load_spec(args.spec)
    target = args.target or spec.target
    if not target:
        print("error: pass --target or set target: in the spec", file=sys.stderr)
        return 2
    _report_warnings(spec)
    files = generate(spec, target)
    if args.stdout:
        for rel, content in files.items():
            print(f"===== {rel} =====")
            print(content)
        return 0
    for p in write_files(files, args.out):
        print(f"wrote {p}")
    return 0


def cmd_signals(args) -> int:
    print("Signals (use in `when:` conditions):")
    for s in SIGNALS.values():
        unit = f" [{s.unit}]" if s.unit else ""
        name = f"{s.key}[N]" if s.indexed else s.key
        print(f"  {name:28} {s.type:6}{unit:7} {s.description}")
    print("\nActions: set_mode, message (+severity), set_servo {channel,pwm,timeout_ms},"
          " set_relay {relay,on}, disarm (needs allow_dangerous)")
    print("\nModes:")
    for v, modes in ARDUPILOT_MODES.items():
        print(f"  ArduPilot {v:6} {', '.join(modes)}")
    print(f"  PX4              {', '.join(sorted(PX4_MODES))}")
    return 0


def cmd_new(args) -> int:
    path = Path(f"{args.name}.yaml")
    if path.exists():
        print(f"error: {path} already exists", file=sys.stderr)
        return 1
    prefix = "".join(w[0] for w in args.name.split("_") if w).upper()[:4] + "_"
    path.write_text(TEMPLATE.format(name=args.name, prefix=prefix))
    print(f"wrote {path}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="uavgen", description="Generate autopilot code from behaviour specs.")
    ap.add_argument("--version", action="version", version=f"uavgen {__version__}")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("validate", help="check a spec for errors and safety issues")
    p.add_argument("spec")
    p.add_argument("--target", choices=list(BACKENDS))
    p.set_defaults(fn=cmd_validate)

    p = sub.add_parser("generate", help="generate code from a spec")
    p.add_argument("spec")
    p.add_argument("--target", "-t", choices=list(BACKENDS))
    p.add_argument("--out", "-o", default="build")
    p.add_argument("--stdout", action="store_true", help="print instead of writing files")
    p.set_defaults(fn=cmd_generate)

    p = sub.add_parser("signals", help="list signals, actions and modes")
    p.set_defaults(fn=cmd_signals)

    p = sub.add_parser("new", help="write a starter spec")
    p.add_argument("name")
    p.set_defaults(fn=cmd_new)

    args = ap.parse_args(argv)
    try:
        return args.fn(args)
    except SpecError as e:
        for err in e.errors:
            print(f"error: {err}", file=sys.stderr)
        return 1
    except FileNotFoundError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
