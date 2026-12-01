"""The sequential refinement loop: generate -> extract -> execute -> feedback -> generate ...

Every generation consumes one step of `num_steps`. A generation without extractable code is recorded
(status no_code, pass 0) and the next step re-sends the same prompt: conditioned on the latest step
that produced code (with its stored feedback, e.g. the same review), or the round-1 prompt if none
did yet. This also applies when a preset's step 1 has no code.

Experiment directory layout (all files written as soon as they are ready):
    config.yaml              resolved model/task/run(/evaluator) configs + CLI overrides
    summary.json             status, finish_reason and per-step results; rewritten after every step
    run.log                  progress log
    step_NN/generation.txt   what the model saw (all input messages), its reasoning trace and its output
    step_NN/generation.json  the same, machine-readable, plus usage / latency / request parameters
    step_NN/code.cpp         extracted solution (absent if none was found)
    step_NN/compile.log      compiler output (if any)
    step_NN/eval.json        per-test verdicts/time/memory with pointers to the test files (no test data)
    step_NN/feedback.txt     feedback on this step's code, as inserted into later prompts (steps with code only)
    step_NN/feedback.json    feedback metadata
    step_NN/evaluator.txt/.json   the reviewer's generation (llm_evaluator)
    done.txt                 only when finished properly: solved, or the step budget was used up;
                             final_passed = latest step with code (0/N if none), plus last_step_status
    error.txt                traceback when the run failed (timeouts, LLM/server errors, ...): no done.txt

Timeouts: model.timeout_s bounds each LLM call, task.run_timeout_s the whole run; none (the default)
disables that check.
"""
from __future__ import annotations

import fcntl
import json
import logging
import math
import os
import shutil
import signal
import sys
import tempfile
import time
import traceback
from pathlib import Path

import yaml

from fbloop.config import Configs
from fbloop.conversation import Round, build_messages
from fbloop.feedback import get_feedback_class
from fbloop.llm import Generation, LLMClient, LLMError, LLMTimeout
from fbloop.paths import resolve_repo_path, tmp_root
from fbloop.prompts import load_prompts
from fbloop.tasks import get_task_class
from fbloop.tasks.base import EvalResult

log = logging.getLogger("fbloop")
SOLVED, BUDGET = "solved", "budget_exhausted"


class RunTimeout(Exception):
    pass


class Interrupted(Exception):
    pass


def _write_json(path: Path, obj) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=1, ensure_ascii=False))
    tmp.replace(path)


def _step_dir(exp: Path, step: int) -> Path:
    d = exp / f"step_{step:02d}"
    d.mkdir(exist_ok=True)
    return d


class Runner:
    def __init__(self, cfgs: Configs):
        self.c = cfgs
        self.exp = cfgs.exp_dir
        self.start = time.time()
        run_timeout = cfgs.task["run_timeout_s"]                 # None = no run deadline
        self.deadline = None if run_timeout is None else self.start + float(run_timeout)
        self.summary: dict = {}

    # ------------------------------------------------------------------ time
    def remaining(self) -> float:
        """Seconds until the run deadline (inf when run_timeout_s is none)."""
        return math.inf if self.deadline is None else self.deadline - time.time()

    def call_timeout(self, per_call: float | None) -> float | None:
        """Timeout for one LLM call: min(per_call, time left in the run); None = no limit at all."""
        left = self.remaining()
        if left <= 0:
            raise RunTimeout(f"run exceeded run_timeout_s={self.c.task['run_timeout_s']}")
        t = left if per_call is None else min(float(per_call), left)
        return None if math.isinf(t) else t

    # ------------------------------------------------------------------ entry
    def run(self) -> int:
        exp = self.exp
        if (exp / "done.txt").exists():
            print(f"done.txt exists, nothing to do: {exp}")
            return 0
        exp.mkdir(parents=True, exist_ok=True)
        lock = open(exp / ".lock", "w")
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print(f"another process is running this experiment: {exp}", file=sys.stderr)
            return 2
        if (exp / "done.txt").exists():       # finished while we were waiting
            print(f"done.txt exists, nothing to do: {exp}")
            return 0
        foreign = [p.name for p in exp.iterdir() if p.is_dir() and not p.name.startswith("step_")]
        if foreign:   # e.g. run_path templates that nest one experiment inside another
            print(f"refusing to clean {exp}: it contains other directories {foreign} (nested experiment?)",
                  file=sys.stderr)
            return 2
        for p in exp.iterdir():                 # start from a clean folder
            if p.name != ".lock":
                shutil.rmtree(p) if p.is_dir() and not p.is_symlink() else p.unlink()

        handler = logging.FileHandler(exp / "run.log")
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        log.addHandler(handler)
        log.setLevel(logging.INFO)
        (exp / "config.yaml").write_text(yaml.safe_dump(
            {**self.c.to_json(), "argv": sys.argv, "host": os.uname().nodename, "pid": os.getpid()}, sort_keys=False))
        self.summary = {"status": "running", "finish_reason": None, "exp_dir": str(exp),
                        "started_at": time.strftime("%Y-%m-%d %H:%M:%S"), "elapsed_s": 0.0, "steps": []}

        old = {s: signal.getsignal(s) for s in (signal.SIGALRM, signal.SIGTERM, signal.SIGINT)}

        def on_alarm(*_):
            raise RunTimeout(f"run exceeded run_timeout_s={self.c.task['run_timeout_s']}")

        def on_term(signum, _):
            raise Interrupted(f"received signal {signum}")

        signal.signal(signal.SIGALRM, on_alarm)
        signal.signal(signal.SIGTERM, on_term)
        signal.signal(signal.SIGINT, on_term)
        if self.deadline is not None:
            signal.setitimer(signal.ITIMER_REAL, max(1.0, self.remaining()))
        try:
            with tempfile.TemporaryDirectory(prefix=f"fbloop-{os.getpid()}-", dir=tmp_root()) as tmp:
                reason = self.loop(Path(tmp))
            signal.setitimer(signal.ITIMER_REAL, 0)
            self.finish("done", reason)
            return 0
        except BaseException as e:            # noqa: BLE001 -- every failure is recorded, then re-raised or mapped
            signal.setitimer(signal.ITIMER_REAL, 0)
            reason = {RunTimeout: "run_timeout", LLMTimeout: "llm_timeout", LLMError: "llm_error",
                      Interrupted: "interrupted", KeyboardInterrupt: "interrupted"}.get(type(e), "error")
            if isinstance(e, LLMTimeout) and self.remaining() <= 1:
                reason = "run_timeout"
            (exp / "error.txt").write_text(f"{reason}: {e}\n\n{traceback.format_exc()}")
            log.error("run failed (%s): %s", reason, e)
            self.finish("failed", reason, error=f"{type(e).__name__}: {e}")
            print(f"FAILED ({reason}): {e}\n  {exp}", file=sys.stderr)
            return 1
        finally:
            for s, h in old.items():
                signal.signal(s, h)
            log.removeHandler(handler)
            handler.close()
            lock.close()

    def finish(self, status: str, reason: str, error: str | None = None) -> None:
        self.summary.update(status=status, finish_reason=reason, elapsed_s=round(time.time() - self.start, 1))
        if error:
            self.summary["error"] = error
        _write_json(self.exp / "summary.json", self.summary)
        if status == "done":
            steps = self.summary["steps"]
            last = steps[-1]
            # final result = the latest step that produced code (0/N if none did); no-code steps don't overwrite it
            coded = [s for s in steps if s["code_extracted"]]
            final = coded[-1] if coded else {"step": None, "passed": 0, "total": last["total"]}
            self.summary["final"] = {"step": final["step"], "passed": final["passed"], "total": final["total"],
                                     "last_step_status": last["status"]}
            _write_json(self.exp / "summary.json", self.summary)
            (self.exp / "done.txt").write_text(
                f"finish_reason: {reason}\nsolved: {reason == SOLVED}\nsteps: {last['step']}\n"
                f"final_passed: {final['passed']}/{final['total']}\nfinal_code_step: {final['step']}\n"
                f"last_step_status: {last['status']}\nelapsed_s: {self.summary['elapsed_s']}\n")
            log.info("finished: %s after %d steps", reason, last["step"])
            print(f"done ({reason}, {last['step']} steps, final {final['passed']}/{final['total']} tests "
                  f"from step {final['step']}): {self.exp}")

    # ------------------------------------------------------------------ the loop
    def loop(self, tmp: Path) -> str:
        c = self.c
        task_cls = get_task_class(c.task["task"])
        P = load_prompts(c.task["prompt_template"], task_cls.name)
        task = task_cls(c.task, P, tmp)
        agent = LLMClient(c.model)
        fb_cls = get_feedback_class(c.task["feedback"])
        feedback = fb_cls(c.task, P, task, LLMClient(c.evaluator) if c.evaluator else None)
        initial = task.initial_prompt()
        self.summary.update(problem=task.describe(), feedback=fb_cls.name, conversation=c.run["conversation"],
                            num_steps=int(c.run["num_steps"]), preset=c.run["preset"])
        log.info("experiment %s | problem %s", self.exp, task.describe())

        # Only steps that produced code become rounds. A no-code step is recorded (pass 0) but never enters
        # the conversation, so the next step's prompt is rebuilt from the same rounds: byte-identical to the
        # failed step's prompt (the round-1 prompt if no step has produced code yet), stored feedback included.
        rounds: list[Round] = []
        n_steps = int(c.run["num_steps"])
        for step in range(1, n_steps + 1):
            sdir = _step_dir(self.exp, step)
            prompt_from = rounds[-1].step if rounds else 0          # 0 = the round-1 prompt
            if step == 1 and c.run["preset"]:
                gen, code, result = self.load_preset(sdir)
                source, prompt_from = "preset", None
            else:
                msgs, conv_meta = build_messages(P, c.run["conversation"], fb_cls.name, initial, rounds,
                                                 int(c.run["history_max_chars"]))
                log.info("step %d: calling %s (%d messages, %d chars)", step, agent.url, len(msgs),
                         sum(len(m["content"]) for m in msgs))
                gen = agent.chat(msgs, timeout=self.call_timeout(c.model["timeout_s"]))
                self.save_generation(sdir, "generation", gen, conv_meta)
                code = task.extract(gen.content)
                if code is not None:
                    (sdir / f"code.{task.SOLUTION_LANG or 'txt'}").write_text(code)
                log.info("step %d: generated in %.0fs (finish_reason=%s, code=%s)", step, gen.latency_s,
                         gen.finish_reason, code is not None)
                result = task.evaluate(code, tmp / f"step_{step:02d}", feedback.keep_outputs())
                self.save_eval(sdir, result)
                source = "generated"
            log.info("step %d: %s %d/%d %s", step, result.status, result.passed, result.total, result.verdicts)
            entry = self.step_entry(step, source, gen, code, result)
            entry["prompt_from_step"] = prompt_from
            self.summary["steps"].append(entry)
            self.summary["elapsed_s"] = round(time.time() - self.start, 1)
            _write_json(self.exp / "summary.json", self.summary)

            if result.all_passed:
                return SOLVED
            if step == n_steps:
                return BUDGET
            if self.remaining() <= 0:
                raise RunTimeout(f"run exceeded run_timeout_s={c.task['run_timeout_s']}")
            if code is None:
                where = f"step {rounds[-1].step}" if rounds else "the round-1 prompt"
                log.info("step %d: no code; step %d retries from %s", step, step + 1, where)
                shutil.rmtree(tmp / f"step_{step:02d}", ignore_errors=True)
                continue
            log.info("step %d: building %s feedback", step, fb_cls.name)
            assert code is not None
            fb = feedback.build(code, result, self.call_timeout)
            log.info("step %d: feedback ready (%d chars)", step, len(fb.text))
            (sdir / "feedback.txt").write_text(fb.text)
            _write_json(sdir / "feedback.json", {"type": fb_cls.name, "chars": len(fb.text), **fb.meta})
            if fb.generation is not None:
                self.save_generation(sdir, "evaluator", fb.generation, {})
            entry["feedback_chars"] = len(fb.text)
            _write_json(self.exp / "summary.json", self.summary)
            rounds.append(Round(step=step, answer=gen.content, code=code, feedback=fb.text))
            shutil.rmtree(tmp / f"step_{step:02d}", ignore_errors=True)
        raise AssertionError("unreachable")

    # ------------------------------------------------------------------ helpers
    def load_preset(self, sdir: Path) -> tuple[Generation, str | None, EvalResult]:
        root = resolve_repo_path(self.c.run["preset"])
        if not (root / "done.txt").exists():
            raise FileNotFoundError(f"preset {root} has no done.txt (failed, unfinished, or not an experiment dir)")
        src = root / "step_01"
        for f in ("generation.json", "eval.json"):
            if not (src / f).exists():
                raise FileNotFoundError(f"preset has no {src / f}")
        for f in src.iterdir():
            if f.is_file() and not f.name.startswith(("feedback", "evaluator")):
                shutil.copy2(f, sdir / f.name)
        g = json.loads((src / "generation.json").read_text())
        gen = Generation(**{k: g[k] for k in Generation.__dataclass_fields__ if k in g})
        code_files = sorted(src.glob("code.*"))
        code = code_files[0].read_text() if code_files else None
        log_file = src / "compile.log"
        result = EvalResult.from_json(json.loads((src / "eval.json").read_text()),
                                      log_file.read_text() if log_file.exists() else "")
        log.info("step 1 loaded from preset %s", src)
        return gen, code, result

    def save_generation(self, sdir: Path, name: str, gen: Generation, extra: dict) -> None:
        (sdir / f"{name}.txt").write_text(gen.to_text())
        _write_json(sdir / f"{name}.json", {**gen.to_json(), "conversation": extra})

    def save_eval(self, sdir: Path, result: EvalResult) -> None:
        if result.compile_log:
            (sdir / "compile.log").write_text(result.compile_log)
        _write_json(sdir / "eval.json", result.to_json())

    def step_entry(self, step, source, gen: Generation, code, result: EvalResult) -> dict:
        return {"step": step, "source": source, "code_extracted": code is not None, "status": result.status,
                "passed": result.passed, "total": result.total,
                "pass_rate": round(result.passed / result.total, 4) if result.total else 0.0,
                "verdicts": result.verdicts, "judge_s": round(result.judge_s, 1),
                "llm": {"latency_s": round(gen.latency_s, 1), "finish_reason": gen.finish_reason,
                        "prompt_tokens": gen.usage.get("prompt_tokens"),
                        "completion_tokens": gen.usage.get("completion_tokens")}}
