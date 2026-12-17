"""Loads prompts/<task>/<template>/prompts.py (plain Python constants; see prompts/lcbpro/base/prompts.py)."""
from __future__ import annotations

import importlib.util
from types import ModuleType

from fbloop.paths import PROMPTS_DIR

REQUIRED = [
    "SYSTEM", "INSTRUCTION", "PROBLEM", "INITIAL", "HISTORY", "FRESH", "HISTORY_OMITTED", "REVISE",
    "VERDICTS", "DETAILED", "DETAILED_TEST", "DETAILED_COMPILE_ERROR", "COMPACT", "COMPACT_TEST",
    "COMPACT_COMPILE_ERROR", "MISMATCH", "MISMATCH_NONE", "END_OF_OUTPUT", "ITEMS", "CHARS", "LINES_OMITTED",
    "LINE_ONE", "LINES", "EMPTY", "CHECKER", "AGGREGATE", "AGGREGATE_COMPILE_ERROR", "AGGREGATE_VERDICT", "REVIEW",
    "EVALUATOR_SYSTEM", "EVALUATOR", "SELF_REFLECTION", "GROUND_TRUTH",
]


def load_prompts(template: str, task: str) -> ModuleType:
    path = PROMPTS_DIR / task / template / "prompts.py"
    if not path.exists():
        raise FileNotFoundError(f"prompt file {path} not found (prompt_template={template!r}, task={task!r})")
    spec = importlib.util.spec_from_file_location(f"fbloop_prompts_{template}_{task}", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    missing = [n for n in REQUIRED if not hasattr(mod, n)]
    if missing:
        raise AttributeError(f"{path} is missing: {', '.join(missing)}")
    return mod
