"""Config loading: configs/{model,task,run}/*.yaml + defaults + CLI overrides -> experiment directory.

Overrides are dotted `namespace.key=value` (value parsed as YAML), namespace in model/task/run/evaluator:
    task.index=12  task.feedback=aggregate  model.port=8003  run.seed=2  model.sampling.temperature=0.6

Experiment directory = <runs_root>/<task_path>/<model_path>/<run_path>. Each *_path is a template
filled from its own (final, overridden) config, so overriding e.g. task.index changes the path:
    task_path   default from the task class, e.g. "lcbpro/{difficulty}/{index}/{feedback_tag}/{prompt_template}"
    model_path  default "{served_model_name}/{reasoning_effort}"
    run_path    default "{num_steps}/{conversation}/{seed}"
"""
from __future__ import annotations

import copy
import re
from dataclasses import dataclass
from pathlib import Path

import yaml

from fbloop.feedback import FEEDBACKS, get_feedback_class
from fbloop.paths import CONFIGS_DIR, resolve_repo_path
from fbloop.tasks import get_task_class

MODEL_DEFAULTS = {
    "model_path": None,
    "host": "localhost",
    "timeout_s": None,                 # wall-clock budget of one LLM call; none = no limit
    "chat_template_kwargs": {},
    "sampling": {},
}
TASK_DEFAULTS = {
    "task_path": None,
    "task": None,
    "feedback": None,                  # detailed / compact / aggregate / llm_evaluator / self_reflection / ground_truth; none (or omitted) = single-step runs only
    "prompt_template": "base",
    "evaluator_model": None,           # llm_evaluator only: a model config name/path; null = the agent's model
    "run_timeout_s": None,             # wall-clock budget of the whole run; none = no limit
}
RUN_DEFAULTS = {
    "run_path": None,
    "seed": 0,                         # repetition id only (does not seed anything)
    "num_steps": 5,                    # max generations, including the first
    "conversation": "history",         # history | fresh | none (single-step runs only)
    "history_max_chars": 400_000,      # history mode: drop middle rounds beyond this many characters
    "preset": None,                    # literal path of an experiment dir whose step 1 is reused
    "runs_root": "runs",
}
NAMESPACES = ("model", "task", "run", "evaluator")


@dataclass
class Configs:
    model: dict
    task: dict
    run: dict
    evaluator: dict | None
    sources: dict
    task_path: str
    model_path: str
    run_path: str

    @property
    def exp_dir(self) -> Path:
        return resolve_repo_path(self.run["runs_root"]) / self.task_path / self.model_path / self.run_path

    def to_json(self) -> dict:
        return {"exp_dir": str(self.exp_dir), "task_path": self.task_path, "model_path": self.model_path,
                "run_path": self.run_path, "sources": self.sources, "model": self.model, "task": self.task,
                "run": self.run, "evaluator": self.evaluator}


def config_file(kind: str, ref: str) -> Path:
    p = Path(ref)
    if p.suffix in (".yaml", ".yml") or "/" in ref:
        return resolve_repo_path(ref) if not p.exists() else p.resolve()
    return CONFIGS_DIR / kind / f"{ref}.yaml"


def load_yaml(path: Path) -> dict:
    if not path.exists():
        raise FileNotFoundError(f"config not found: {path}")
    return yaml.safe_load(path.read_text()) or {}


def deep_merge(base: dict, upd: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in upd.items():
        out[k] = deep_merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else copy.deepcopy(v)
    return out


def parse_overrides(items: list[str]) -> dict[str, dict]:
    out: dict[str, dict] = {ns: {} for ns in NAMESPACES}
    for it in items:
        if "=" not in it:
            raise ValueError(f"override {it!r} is not of the form namespace.key=value")
        key, val = it.split("=", 1)
        parts = key.split(".")
        if parts[0] not in NAMESPACES or len(parts) < 2:
            raise ValueError(f"override {it!r}: key must start with one of {NAMESPACES}")
        d = out[parts[0]]
        for p in parts[1:-1]:
            d = d.setdefault(p, {})
        d[parts[-1]] = yaml.safe_load(val) if val != "" else ""
    return out


def check_keys(where: str, given: dict, allowed: set[str]) -> None:
    unknown = sorted(set(given) - allowed)
    if unknown:
        raise KeyError(f"{where}: unknown keys {unknown}; allowed: {sorted(allowed)}")


def fill(template: str, fields: dict, what: str) -> str:
    try:
        path = template.format_map(fields)
    except KeyError as e:
        raise KeyError(f"{what} template {template!r} uses unknown field {e}; available: {sorted(fields)}") from None
    path = re.sub(r"/+", "/", path).strip("/")
    if not path or any(part in ("", ".", "..") for part in path.split("/")):
        raise ValueError(f"{what} {path!r} is not a valid relative path")
    return path


def scalars(d: dict) -> dict:
    return {k: v for k, v in d.items() if not isinstance(v, (dict, list))}


def parse_timeout(value, what: str) -> float | None:
    """A timeout in seconds (> 0), or none/null = no limit."""
    if value is None or (isinstance(value, str) and value.strip().lower() == "none"):
        return None
    try:
        t = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{what} must be a number of seconds or none, got {value!r}") from None
    if not t > 0:
        raise ValueError(f"{what} must be > 0 (or none for no limit), got {value!r}")
    return t


def load_model(ref: str, override: dict) -> tuple[dict, Path]:
    path = config_file("model", ref)
    cfg = deep_merge(deep_merge(MODEL_DEFAULTS, load_yaml(path)), override)
    for k in ("port",):
        if k not in cfg:
            raise KeyError(f"model config {path} has no {k!r}")
    if not (cfg.get("served_model_name") or cfg.get("hf_model")):
        raise KeyError(f"model config {path} needs served_model_name or hf_model")
    return cfg, path


def model_fields(cfg: dict) -> dict:
    f = scalars(cfg)
    f["served_model_name"] = cfg.get("served_model_name") or cfg.get("hf_model")
    f["reasoning_effort"] = (cfg.get("chat_template_kwargs") or {}).get("reasoning_effort", "default")
    return f


def resolve(model_ref: str, task_ref: str, run_ref: str, overrides: list[str] | None = None) -> Configs:
    ov = parse_overrides(overrides or [])

    model, model_src = load_model(model_ref, ov["model"])
    model_path = fill(model.get("model_path") or "{served_model_name}/{reasoning_effort}", model_fields(model), "model_path")
    model["model_path_resolved"] = model_path

    task_src = config_file("task", task_ref)
    task_yaml = deep_merge(load_yaml(task_src), ov["task"])
    if not task_yaml.get("task"):
        raise KeyError(f"task config {task_src} must set 'task'")
    task_yaml["feedback"] = task_yaml.get("feedback") or "none"      # no feedback type: single-step runs only
    task_cls = get_task_class(task_yaml["task"])
    fb_cls = get_feedback_class(task_yaml["feedback"])
    allowed = set(TASK_DEFAULTS) | set(task_cls.DEFAULTS) | {k for c in FEEDBACKS.values() for k in c.DEFAULTS}
    check_keys(f"task config {task_src} (+ overrides)", task_yaml, allowed)
    task = deep_merge(deep_merge(deep_merge(TASK_DEFAULTS, task_cls.DEFAULTS), fb_cls.DEFAULTS), task_yaml)

    fb_cls.check(task_cls, task)

    evaluator = None
    if fb_cls.uses_evaluator:
        if task["evaluator_model"]:
            evaluator, _ = load_model(str(task["evaluator_model"]), {})
        else:
            evaluator = copy.deepcopy(model)
        evaluator = deep_merge(evaluator, ov["evaluator"])
        evaluator["model_path_resolved"] = fill(evaluator.get("model_path") or "{served_model_name}/{reasoning_effort}",
                                                model_fields(evaluator), "evaluator model_path")
        tag = f"{fb_cls.name}-{evaluator['model_path_resolved'].replace('/', '-')}"
    else:
        tag = fb_cls.name
        if any(ov["evaluator"].values()):
            raise ValueError("evaluator.* overrides given but the feedback type uses no evaluator")
    fields = {**scalars(task), **task_cls.path_fields(task), "feedback_tag": tag}
    task_path = fill(task.get("task_path") or task_cls.DEFAULT_PATH, fields, "task_path")

    run_src = config_file("run", run_ref)
    run_yaml = deep_merge(load_yaml(run_src), ov["run"])
    check_keys(f"run config {run_src} (+ overrides)", run_yaml, set(RUN_DEFAULTS))
    run = deep_merge(RUN_DEFAULTS, run_yaml)
    if run["conversation"] not in ("history", "fresh", "none"):
        raise ValueError(f"run.conversation must be history, fresh or none, got {run['conversation']!r}")
    if run["conversation"] == "none" and int(run["num_steps"]) != 1:
        raise ValueError(f"run config {run_src} has conversation: none, which only works with num_steps: 1 "
                         f"(got {run['num_steps']}); use history or fresh for longer runs")
    if int(run["num_steps"]) < 1:
        raise ValueError("run.num_steps must be >= 1")
    if fb_cls.name == "none" and int(run["num_steps"]) != 1:
        raise ValueError(f"task config {task_src} has no feedback type, so it only works with num_steps: 1 "
                         f"(got {run['num_steps']}); pick a feedback type for longer runs")
    run_path = fill(run.get("run_path") or "{num_steps}/{conversation}/{seed}", scalars(run), "run_path")

    model["timeout_s"] = parse_timeout(model["timeout_s"], "model.timeout_s")
    if evaluator is not None:
        evaluator["timeout_s"] = parse_timeout(evaluator["timeout_s"], "evaluator.timeout_s")
    task["run_timeout_s"] = parse_timeout(task["run_timeout_s"], "task.run_timeout_s")

    sources = {"model": str(model_src), "task": str(task_src), "run": str(run_src), "overrides": list(overrides or [])}
    return Configs(model=model, task=task, run=run, evaluator=evaluator, sources=sources,
                   task_path=task_path, model_path=model_path, run_path=run_path)
