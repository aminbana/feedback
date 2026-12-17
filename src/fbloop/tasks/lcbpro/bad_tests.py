"""Known-bad official tests (bad_tests.yaml)."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import yaml

from fbloop.tasks.lcbpro.prepare import TESTS_REV

LIST = Path(__file__).with_name("bad_tests.yaml")


@lru_cache(maxsize=1)
def load_bad_tests() -> dict[str, frozenset[int]]:
    d = yaml.safe_load(LIST.read_text())
    if d["revision"] != TESTS_REV:
        raise RuntimeError(f"{LIST} is for test revision {d['revision']}, but prepare.py pins {TESTS_REV}: re-check the list")
    return {str(pid): frozenset(ids) for pid, ids in d["tests"].items()}


def good_cases(pid: str, cases: list[int]) -> list[int]:
    """`cases` without the known-bad ones."""
    bad = load_bad_tests().get(pid, frozenset())
    if not bad <= set(cases):
        raise RuntimeError(f"{LIST}: {pid} has no tests {sorted(bad - set(cases))}")
    return [c for c in cases if c not in bad]
