"""Builds the agent's messages for each step.

Step 1 (both styles): [user: initial prompt].
history: [user: initial, assistant: answer_1, user: feedback_1, ..., assistant: answer_n, user: feedback_n].
         Answers are final outputs only (no reasoning). If the total exceeds `history_max_chars`, keep
         round 1 + its feedback and as many of the latest rounds as fit (the latest is always kept).
fresh:   [user: initial + previous code + its feedback], nothing else.
none:    single-step runs only (num_steps: 1), e.g. preset generation: step 1 is shared by all styles.
Rounds are only the steps that produced code; no-code steps are left out (the loop retries them).
"""
from __future__ import annotations

from dataclasses import dataclass
from types import ModuleType


@dataclass
class Round:
    step: int
    answer: str            # the agent's final output (reasoning excluded)
    code: str              # extracted solution
    feedback: str          # feedback body on this round's code


def _chars(msgs: list[dict]) -> int:
    return sum(len(m["content"]) for m in msgs)


def build_messages(P: ModuleType, style: str, feedback_type: str, initial: str, rounds: list[Round],
                   max_chars: int) -> tuple[list[dict], dict]:
    msgs = [{"role": "system", "content": P.SYSTEM}] if P.SYSTEM else []
    if not rounds:
        return msgs + [{"role": "user", "content": initial}], {"rounds_shown": []}
    revise = P.REVISE[feedback_type]

    if style == "fresh":
        last = rounds[-1]
        content = P.FRESH.format(initial=initial, code=last.code, feedback=last.feedback, revise=revise)
        return msgs + [{"role": "user", "content": content}], {"rounds_shown": [last.step]}

    if style == "none":
        raise ValueError("conversation 'none' has no step 2 (it requires num_steps: 1)")
    if style != "history":
        raise ValueError(f"unknown conversation style {style!r}")

    def pair(r: Round) -> list[dict]:
        return [{"role": "assistant", "content": r.answer},
                {"role": "user", "content": P.HISTORY.format(feedback=r.feedback, revise=revise)}]

    base = [{"role": "user", "content": initial}] + pair(rounds[0])
    rest = rounds[1:]
    budget = max_chars - _chars(msgs + base)
    kept: list[Round] = []
    for r in reversed(rest):
        c = _chars(pair(r))
        if kept and c > budget:
            break
        kept.insert(0, r)
        budget -= c
    omitted = rest[:len(rest) - len(kept)]
    if omitted:
        base[-1]["content"] += "\n\n" + P.HISTORY_OMITTED.format(first=omitted[0].step, last=omitted[-1].step)
    out = msgs + base
    for r in kept:
        out += pair(r)
    return out, {"rounds_shown": [rounds[0].step] + [r.step for r in kept],
                 "rounds_omitted": [r.step for r in omitted], "chars": _chars(out)}
