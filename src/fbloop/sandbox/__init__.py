"""Sandboxed execution of untrusted programs.

Backends are registered in SANDBOXES and picked by the `sandbox` key of the task config.
`noroot` (default) needs no root: rlimits + Landlock + seccomp via a small C helper (fbsandbox.c),
compiled on first use. Another backend (e.g. go-judge) only needs to implement `Sandbox.run`.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path

from fbloop.paths import data_root

_SRC = Path(__file__).with_name("fbsandbox.c")


@dataclass
class RunStats:
    exit_code: int | None
    signal: int | None
    cpu_ms: int
    wall_ms: int
    maxrss_kb: int
    wall_timeout: bool
    setup_error: str | None
    errno: int
    landlock_abi: int


class Sandbox(ABC):
    @abstractmethod
    def run(self, argv: list[str], *, stdin: Path | None = None, stdout: Path | None = None,
            stderr: Path | None = None, cwd: Path | None = None, cpu_ms: int, wall_ms: int,
            as_mb: int = 0, stack_mb: int = 0, fsize_mb: int = 0, restrict: bool = True) -> RunStats:
        """Run argv to completion under the limits. `restrict` = untrusted code (no fs/net/fork)."""


class NoRootSandbox(Sandbox):
    def __init__(self) -> None:
        self.helper = _ensure_helper()

    def run(self, argv, *, stdin=None, stdout=None, stderr=None, cwd=None, cpu_ms, wall_ms,
            as_mb=0, stack_mb=0, fsize_mb=0, restrict=True) -> RunStats:
        cmd = [str(self.helper), "--cpu-ms", str(int(cpu_ms)), "--wall-ms", str(int(wall_ms)),
               "--as-mb", str(int(as_mb)), "--stack-mb", str(int(stack_mb)), "--fsize-mb", str(int(fsize_mb))]
        for flag, p in (("--stdin", stdin), ("--stdout", stdout), ("--stderr", stderr), ("--cwd", cwd)):
            if p is not None:
                cmd += [flag, str(p)]
        if restrict:
            cmd.append("--restrict")
        cmd += ["--", *map(str, argv)]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=wall_ms / 1000 + 60)
        if r.returncode != 0:
            raise RuntimeError(f"fbsandbox failed ({r.returncode}): {r.stderr.strip()}")
        return RunStats(**json.loads(r.stdout))


SANDBOXES = {"noroot": NoRootSandbox}


def make_sandbox(name: str) -> Sandbox:
    if name not in SANDBOXES:
        raise ValueError(f"unknown sandbox {name!r}; available: {sorted(SANDBOXES)}")
    return SANDBOXES[name]()


def _ensure_helper() -> Path:
    """Compile fbsandbox.c into <data>/bin once per source version (atomic: safe for parallel runs)."""
    src = _SRC.read_bytes()
    out = data_root() / "bin" / f"fbsandbox-{hashlib.sha1(src).hexdigest()[:12]}"
    if out.exists():
        return out
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(f"{out.name}.{os.getpid()}.tmp")
    r = subprocess.run(["gcc", "-O2", "-Wall", "-o", str(tmp), str(_SRC)], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"cannot compile the sandbox helper:\n{r.stderr}")
    tmp.replace(out)
    return out
