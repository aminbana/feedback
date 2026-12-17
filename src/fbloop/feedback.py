"""Feedback types. Each turns the evaluation of step t into the text the agent sees at step t+1.
The code is always fully executed and recorded; feedback types differ only in what they reveal.

    detailed         raw input / output / expected output (+ checker message) of the k shortest failing tests
    compact          same tests, long arrays as `head ... tail [n items]`, plus token mismatch statistics
    aggregate        pass rate and verdict counts only
    llm_evaluator    a fresh-context LLM reviews problem + code (no execution results) and prescribes fixes
    self_reflection  no external information
    ground_truth     the problem's human-written editorial (no execution results beyond "incorrect")

Feedback is only built for steps that produced code: a no-code step is retried instead (see loop.py).
All wording comes from the prompt file (prompts/<task>/<template>/prompts.py). To add a type: subclass
Feedback, register it in FEEDBACKS, and add its prompt variants (REVISE[<name>], ...) to the prompt files.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from types import ModuleType
from typing import Callable

from fbloop.llm import Generation, LLMClient
from fbloop.tasks.base import COMPILE_ERROR, OK, EvalResult, Task, TestResult


@dataclass
class FeedbackOut:
    text: str
    meta: dict = field(default_factory=dict)
    generation: Generation | None = None      # the reviewer's generation (llm_evaluator)


class Feedback:
    name = ""
    DEFAULTS: dict = {}
    uses_evaluator = False

    def __init__(self, cfg: dict, prompts: ModuleType, task: Task, evaluator: LLMClient | None = None):
        self.cfg, self.P, self.task, self.evaluator = cfg, prompts, task, evaluator

    @classmethod
    def check(cls, task_cls: type[Task], cfg: dict) -> None:
        """Raise if this feedback cannot work for the configured problem. Called when the configs are resolved,
        so before any LLM call."""

    def keep_outputs(self) -> int:
        """How many failed-test outputs the judge should keep for this feedback."""
        return 0

    def build(self, code: str, result: EvalResult,
              timeout: Callable[[float | None], float | None]) -> FeedbackOut:
        """`code` is never None here; `timeout(per_call_s)` gives the time left for an LLM call (None = no limit)."""
        raise NotImplementedError


def _text(b: bytes) -> str:
    return b.decode("utf-8", errors="replace").rstrip("\n")


def _shortest_failed(result: EvalResult, k: int) -> list[TestResult]:
    return sorted(result.failed(), key=lambda t: (t.input_bytes, t.id))[:k]


class DetailedFeedback(Feedback):
    name = "detailed"
    DEFAULTS = {"k": 3}

    def keep_outputs(self):
        return int(self.cfg["k"])

    def build(self, code, result, timeout):
        P = self.P
        if result.status == COMPILE_ERROR:
            return FeedbackOut(P.DETAILED_COMPILE_ERROR.format(log=result.compile_log.rstrip()))
        shown = _shortest_failed(result, int(self.cfg["k"]))
        outs = self.task.get_outputs(code, result, shown)
        blocks = []
        for t in shown:
            inp, exp = self.task.read_test(t)
            blocks.append(P.DETAILED_TEST.format(
                id=t.id, verdict=P.VERDICTS.get(t.verdict, t.verdict),
                checker=P.CHECKER.format(message=t.checker) if t.checker else "",
                input=_text(inp) or P.EMPTY, output=_text(outs[t.id]) or P.EMPTY, expected=_text(exp) or P.EMPTY))
        text = P.DETAILED.format(passed=result.passed, total=result.total, tests="\n\n".join(blocks))
        return FeedbackOut(text, {"shown_tests": [t.id for t in shown]})


class CompactFeedback(Feedback):
    name = "compact"
    DEFAULTS = {"k": 3, "head_items": 5, "tail_items": 5, "head_lines": 3, "tail_lines": 3,
                "head_chars": 10, "tail_chars": 10, "compile_log_lines": 30}

    def keep_outputs(self):
        return int(self.cfg["k"])

    # -- abbreviation helpers (public so they can be unit-tested) --
    def token(self, tok: str) -> str:
        h, t = int(self.cfg["head_chars"]), int(self.cfg["tail_chars"])
        if len(tok) <= h + t:
            return tok
        return f"{tok[:h]}...{tok[-t:]} " + self.P.CHARS.format(n=len(tok))

    def line(self, line: str) -> str:
        toks = [self.token(x) for x in line.split()]
        h, t = int(self.cfg["head_items"]), int(self.cfg["tail_items"])
        if len(toks) <= h + t:
            return " ".join(toks)
        return " ".join(toks[:h]) + " ... " + " ".join(toks[-t:]) + " " + self.P.ITEMS.format(n=len(toks))

    def block(self, text: str) -> tuple[str, str]:
        """(abbreviated text, line-count label)"""
        lines = text.split("\n") if text else []
        n = len(lines)
        label = self.P.LINE_ONE if n == 1 else self.P.LINES.format(n=n)
        if n == 0:
            return self.P.EMPTY, label
        h, t = int(self.cfg["head_lines"]), int(self.cfg["tail_lines"])
        if n > h + t:
            shown = [self.line(x) for x in lines[:h]] + [self.P.LINES_OMITTED] + [self.line(x) for x in lines[n - t:]]
        else:
            shown = [self.line(x) for x in lines]
        return "\n".join(shown), label

    def mismatch(self, out: str, exp: str) -> str:
        P = self.P
        o, e = out.split(), exp.split()
        count = sum(a != b for a, b in zip(o, e)) + abs(len(o) - len(e))
        if count == 0:
            return P.MISMATCH_NONE
        i = next((j for j, (a, b) in enumerate(zip(o, e)) if a != b), min(len(o), len(e)))
        line, tok = _locate(exp if i < len(e) else out, i)
        got = f"'{self.token(o[i])}'" if i < len(o) else P.END_OF_OUTPUT
        want = f"'{self.token(e[i])}'" if i < len(e) else P.END_OF_OUTPUT
        return P.MISMATCH.format(count=count, total=len(e), line=line, token=tok, got=got, expected=want)

    def build(self, code, result, timeout):
        P = self.P
        if result.status == COMPILE_ERROR:
            lines = result.compile_log.rstrip().split("\n")
            m = int(self.cfg["compile_log_lines"])
            log = "\n".join(lines[:m] + ([P.LINES_OMITTED] if len(lines) > m else []))
            return FeedbackOut(P.COMPACT_COMPILE_ERROR.format(n=len(lines), log=log))
        shown = _shortest_failed(result, int(self.cfg["k"]))
        outs = self.task.get_outputs(code, result, shown)
        blocks = []
        for t in shown:
            inp, exp = self.task.read_test(t)
            inp, out, exp = _text(inp), _text(outs[t.id]), _text(exp)
            (ib, il), (ob, ol), (eb, el) = self.block(inp), self.block(out), self.block(exp)
            blocks.append(P.COMPACT_TEST.format(
                id=t.id, verdict=P.VERDICTS.get(t.verdict, t.verdict),
                checker=P.CHECKER.format(message=t.checker) if t.checker else "",
                input=ib, input_lines=il, output=ob, output_lines=ol, expected=eb, expected_lines=el,
                mismatch=self.mismatch(out, exp)))
        text = P.COMPACT.format(passed=result.passed, total=result.total, tests="\n\n".join(blocks))
        return FeedbackOut(text, {"shown_tests": [t.id for t in shown]})


def _locate(text: str, idx: int) -> tuple[int, int]:
    """1-based (line, token-in-line) of the idx-th whitespace token of text."""
    seen = 0
    for ln, line in enumerate(text.split("\n"), 1):
        n = len(line.split())
        if idx < seen + n:
            return ln, idx - seen + 1
        seen += n
    return ln, 1


class AggregateFeedback(Feedback):
    name = "aggregate"

    def build(self, code, result, timeout):
        P = self.P
        if result.status == COMPILE_ERROR:
            return FeedbackOut(P.AGGREGATE_COMPILE_ERROR.format(total=result.total))
        counts = sorted(((v, c) for v, c in result.verdicts.items() if v != OK), key=lambda x: (-x[1], x[0]))
        verdicts = ", ".join(P.AGGREGATE_VERDICT.format(name=P.VERDICTS.get(v, v), count=c) for v, c in counts)
        return FeedbackOut(P.AGGREGATE.format(passed=result.passed, total=result.total, verdicts=verdicts))


class LLMEvaluatorFeedback(Feedback):
    name = "llm_evaluator"
    uses_evaluator = True

    def build(self, code, result, timeout):
        P = self.P
        msgs = [{"role": "system", "content": P.EVALUATOR_SYSTEM}] if P.EVALUATOR_SYSTEM else []
        msgs.append({"role": "user", "content": P.EVALUATOR.format(problem=self.task.problem_text(), code=code)})
        gen = self.evaluator.chat(msgs, timeout=timeout(self.evaluator.cfg["timeout_s"]))
        return FeedbackOut(P.REVIEW.format(review=gen.content.strip()), {"evaluator": self.evaluator.name}, gen)


class SelfReflectionFeedback(Feedback):
    name = "self_reflection"

    def build(self, code, result, timeout):
        return FeedbackOut(self.P.SELF_REFLECTION)


class GroundTruthFeedback(Feedback):
    """The same editorial at every step; a problem without one is rejected up front."""
    name = "ground_truth"

    @classmethod
    def check(cls, task_cls, cfg):
        task_cls.ground_truth_hint(cfg)

    def build(self, code, result, timeout):
        return FeedbackOut(self.P.GROUND_TRUTH.format(hint=self.task.ground_truth_hint(self.cfg)))


class NoFeedback(Feedback):
    """No feedback type: only for single-step runs (num_steps: 1), e.g. generating shared presets.
    The config loader rejects it for num_steps > 1, so build() is never reached."""
    name = "none"

    def build(self, code, result, timeout):
        raise RuntimeError("feedback type 'none' cannot build feedback (it requires num_steps: 1)")


FEEDBACKS: dict[str, type[Feedback]] = {c.name: c for c in (
    DetailedFeedback, CompactFeedback, AggregateFeedback, LLMEvaluatorFeedback, SelfReflectionFeedback,
    GroundTruthFeedback, NoFeedback)}


def get_feedback_class(name: str) -> type[Feedback]:
    if name not in FEEDBACKS:
        raise ValueError(f"unknown feedback type {name!r}; available: {sorted(FEEDBACKS)}")
    return FEEDBACKS[name]
