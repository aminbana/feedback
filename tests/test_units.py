"""Fast tests that need neither the dataset nor an LLM."""
import pytest

from fbloop.config import parse_overrides, resolve
from fbloop.conversation import Round, build_messages
from fbloop.feedback import AggregateFeedback, CompactFeedback
from fbloop.prompts import load_prompts
from fbloop.tasks.base import COMPILE_ERROR, JUDGED, EvalResult, TestResult
from fbloop.tasks.lcbpro.extract import extract_longest_cpp_code

P = load_prompts("base", "lcbpro")


# ---------------------------------------------------------------- config
def test_overrides_parse():
    ov = parse_overrides(["task.index=3", "model.port=8003", "model.sampling.temperature=0.6", "run.preset=null"])
    assert ov["task"] == {"index": 3} and ov["model"]["sampling"] == {"temperature": 0.6}
    assert ov["run"] == {"preset": None}
    with pytest.raises(ValueError):
        parse_overrides(["index=3"])


def test_paths_follow_overrides():
    a = resolve("qwen3.8-27b-medium", "lcbpro_detailed", "steps5_history")
    b = resolve("qwen3.8-27b-medium", "lcbpro_detailed", "steps5_history", ["task.index=7", "run.seed=2"])
    assert a.task_path == "lcbpro/easy/0/detailed/base" and a.run_path == "5/history/0"
    assert b.task_path == "lcbpro/easy/7/detailed/base" and b.run_path == "5/history/2"
    c = resolve("qwen3.8-27b-medium", "lcbpro_detailed", "steps5_history", ["task.feedback=aggregate"])
    assert c.task_path == "lcbpro/easy/0/aggregate/base"      # YAML key k is tolerated after switching type
    assert str(a.exp_dir).endswith("runs/lcbpro/easy/0/detailed/base/qwen3.8-27b-medium/5/history/0")


def test_default_model_path_and_unknown_key():
    c = resolve("qwen3.8-27b-medium", "lcbpro_aggregate", "steps5_fresh", ["model.model_path=null"])
    assert c.model_path == "Qwen3.8-27B/medium"
    with pytest.raises(KeyError):
        resolve("qwen3.8-27b-medium", "lcbpro_aggregate", "steps5_fresh", ["task.idx=3"])
    with pytest.raises(KeyError):
        resolve("qwen3.8-27b-medium", "lcbpro_aggregate", "steps5_fresh", ["run.num_step=3"])


def test_generic_task_for_presets():
    c = resolve("qwen3.8-27b-medium", "lcbpro", "steps1", ["task.index=7", "run.seed=2"])
    assert c.task["feedback"] == "none" and c.task_path == "lcbpro/easy/7/none/base" and c.run_path == "1/none/2"
    assert c.run["conversation"] == "none"
    assert str(c.exp_dir).endswith("runs/lcbpro/easy/7/none/base/qwen3.8-27b-medium/1/none/2")
    with pytest.raises(ValueError, match="conversation: none"):
        resolve("qwen3.8-27b-medium", "lcbpro_detailed", "steps5_history", ["run.conversation=none"])
    with pytest.raises(ValueError, match="conversation: none"):
        resolve("qwen3.8-27b-medium", "lcbpro_detailed", "steps1", ["run.num_steps=3"])
    with pytest.raises(ValueError, match="num_steps: 1"):
        resolve("qwen3.8-27b-medium", "lcbpro", "steps5_history")
    with pytest.raises(ValueError, match="num_steps: 1"):
        resolve("qwen3.8-27b-medium", "lcbpro_detailed", "steps5_history", ["task.feedback=null"])


def test_evaluator_config():
    c = resolve("qwen3.8-27b-medium", "lcbpro_llm_evaluator", "steps5_history", ["model.port=8004"])
    assert c.evaluator["port"] == 8004            # defaults to the agent's (overridden) model
    c = resolve("qwen3.8-27b-medium", "lcbpro_llm_evaluator", "steps5_history",
                ["task.evaluator_model=qwen3.8-27b-xhigh", "evaluator.port=8003"])
    assert c.evaluator["port"] == 8003 and c.evaluator["chat_template_kwargs"]["reasoning_effort"] == "xhigh"
    assert c.task_path == "lcbpro/easy/0/llm_evaluator-qwen3.8-27b-xhigh/base"
    with pytest.raises(ValueError):
        resolve("qwen3.8-27b-medium", "lcbpro_detailed", "steps5_history", ["evaluator.port=8003"])


# ---------------------------------------------------------------- extraction
def test_extract():
    t = "x\n```cpp\n#include <a>\nint main(){}\n```\nmore\n```cpp\n#include <b>\nint main(){return 1;}\n```\n"
    assert extract_longest_cpp_code(t) == "#include <b>\nint main(){return 1;}"
    assert extract_longest_cpp_code("#include <x>\nint main() { if (1) { } }\ntrailing") == \
        "#include <x>\nint main() { if (1) { } }"
    assert extract_longest_cpp_code("no code here") is None


# ---------------------------------------------------------------- conversation
def rounds(n, size=10):
    return [Round(step=i, answer=f"A{i}" + "x" * size, code=f"code{i}", feedback=f"F{i}") for i in range(1, n + 1)]


def test_history_full_and_fresh():
    msgs, meta = build_messages(P, "history", "aggregate", "INIT", rounds(3), 10**6)
    assert [m["role"] for m in msgs] == ["user", "assistant", "user", "assistant", "user", "assistant", "user"]
    assert msgs[0]["content"] == "INIT" and msgs[-1]["content"].startswith("F3") and meta["rounds_omitted"] == []
    msgs, meta = build_messages(P, "fresh", "aggregate", "INIT", rounds(3), 10**6)
    assert len(msgs) == 1 and "code3" in msgs[0]["content"] and "F3" in msgs[0]["content"]
    assert msgs[0]["content"].startswith("INIT") and "code2" not in msgs[0]["content"]
    assert build_messages(P, "fresh", "aggregate", "INIT", [], 10)[0] == [{"role": "user", "content": "INIT"}]


def test_history_truncation_keeps_first_and_latest():
    rs = rounds(6, size=1000)
    msgs, meta = build_messages(P, "history", "detailed", "INIT", rs, 3500)
    assert meta["rounds_shown"][0] == 1 and meta["rounds_shown"][-1] == 6
    assert meta["rounds_omitted"] == [2, 3, 4] and meta["rounds_shown"] == [1, 5, 6]
    assert "[rounds 2-4 omitted]" in msgs[2]["content"]
    msgs, meta = build_messages(P, "history", "detailed", "INIT", rs, 10)   # latest round always kept
    assert meta["rounds_shown"] == [1, 6]


# ---------------------------------------------------------------- feedback rendering
def compact():
    cfg = {**CompactFeedback.DEFAULTS}
    return CompactFeedback(cfg, P, task=None)


def test_compact_line_block_token():
    c = compact()
    assert c.line("1 2 3") == "1 2 3"
    assert c.line(" ".join(map(str, range(100)))) == "0 1 2 3 4 ... 95 96 97 98 99 [100 items]"
    assert c.token("a" * 5) == "aaaaa"
    assert c.token("abcdefghij" + "x" * 30 + "0123456789") == "abcdefghij...0123456789 [50 chars]"
    text, label = c.block("\n".join(str(i) for i in range(10)))
    assert label == "10 lines" and text == "0\n1\n2\n...\n7\n8\n9"
    assert c.block("") == ("(empty)", "0 lines") and c.block("5")[1] == "1 line"


def test_compact_mismatch():
    c = compact()
    assert c.mismatch("1 2 3\n4 5", "1 2 3\n4 6") == \
        "Mismatched tokens: 1 of 5; first at line 2, token 2: got '5', expected '6'"
    assert c.mismatch("1 2", "1 2 3 4") == "Mismatched tokens: 2 of 4; first at line 1, token 3: got <end>, expected '3'"
    assert c.mismatch("1 2", "1   2\n").startswith("Mismatched tokens: 0")


def test_aggregate_text():
    t = lambda i, v: TestResult(id=i, verdict=v, time_ms=0, memory_kb=0, input="", answer="", input_bytes=i)
    r = EvalResult(status=JUDGED, passed=1, total=5, tests=[t(1, "OK"), t(2, "WA"), t(3, "WA"), t(4, "TLE"), t(5, "WA")])
    agg = AggregateFeedback({}, P, task=None)
    assert agg.build("c", r, None).text == "Your code passed 1/5 tests (wrong answer: 3, time limit exceeded: 1)."
    assert agg.build("c", EvalResult(status=COMPILE_ERROR, passed=0, total=5), None).text == \
        "Your code failed to compile, so it passed 0/5 tests."
