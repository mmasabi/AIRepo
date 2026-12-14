"""Spec -> files, with target-specific checks."""

from __future__ import annotations

from pathlib import Path

from . import __version__
from .backends import BACKENDS
from .spec import Spec, SpecError, check_target


def generate(spec: Spec, target: str) -> dict[str, str]:
    if target not in BACKENDS:
        raise SpecError([f"unknown target {target!r}; choose from {', '.join(BACKENDS)}"])
    errors = check_target(spec, target)
    if errors:
        raise SpecError(errors)
    return BACKENDS[target](spec, __version__)


def write_files(files: dict[str, str], out_dir: str | Path) -> list[Path]:
    out = Path(out_dir)
    written = []
    for rel, content in files.items():
        path = out / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
        written.append(path)
    return written
