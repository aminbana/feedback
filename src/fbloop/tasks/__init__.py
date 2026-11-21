"""Task registry: name (the `task` key of a task YAML) -> Task class."""
from __future__ import annotations

from fbloop.tasks.base import Task


def _lcbpro():
    from fbloop.tasks.lcbpro.task import LCBProTask
    return LCBProTask


TASKS = {"lcbpro": _lcbpro}


def get_task_class(name: str) -> type[Task]:
    if name not in TASKS:
        raise ValueError(f"unknown task {name!r}; available: {sorted(TASKS)}")
    return TASKS[name]()
