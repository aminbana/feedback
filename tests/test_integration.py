"""Judge + full loop against a fake vLLM server (needs problem 1983A = lcbpro easy/0 downloaded)."""
import json
import os
from pathlib import Path

import pytest

from conftest import (BAD_1983A, BSS_1983A, CE_1983A, GOOD_1983A, TLE_1983A, answer, needs_1983A)
from fbloop.config import resolve
from fbloop.loop import Runner
from fbloop.prompts import load_prompts
from fbloop.tasks.lcbpro.ground_truth import ground_truth_dir
from fbloop.tasks.lcbpro.task import LCBProTask

P = load_prompts("base", "lcbpro")
pytestmark = needs_1983A


def task(tmp_path, **kw):
    cfg = {**LCBProTask.DEFAULTS, "difficulty": "easy", "index": 0, **kw}
    return LCBProTask(cfg, P, tmp_path)


def test_judge_verdicts(tmp_path):
    t = task(tmp_path)
    r = t.evaluate(GOOD_1983A, tmp_path / "good")
    assert r.status == "judged" and r.all_passed, r.verdicts
    r = t.evaluate(BAD_1983A, tmp_path / "bad", keep_failed_outputs=2)
    assert r.passed < r.total and set(r.verdicts) <= {"OK", "WA"} and r.verdicts.get("WA")
    assert len(r.outputs) == 2 and all(p.exists() for p in r.outputs.values())
    assert all(x.checker for x in r.failed())
    assert t.evaluate(CE_1983A, tmp_path / "ce").status == "compile_error"
    assert t.evaluate(None, tmp_path / "none").status == "no_code"
    r = t.evaluate(BSS_1983A, tmp_path / "bss")
    assert set(r.verdicts) == {"MLE"}
    r = task(tmp_path, judge_workers=8).evaluate(TLE_1983A, tmp_path / "tle")
    assert set(r.verdicts) == {"TLE"}
    j = json.dumps(r.to_json())      # pointers only, no test data
    assert "testdata/1.in" in j and len(j) < 50_000


def run(tmp_path, fake, feedback, run_cfg="steps5_history", extra=()):
    """feedback=None -> the generic task config (no feedback type, used to generate presets)"""
    ov = [f"model.port={fake.port}", f"run.runs_root={tmp_path}/runs", *extra]
    return resolve("qwen3.8-27b-medium", f"lcbpro_{feedback}" if feedback else "lcbpro", run_cfg, ov)


@pytest.mark.parametrize("feedback", ["detailed", "compact", "aggregate", "llm_evaluator", "self_reflection",
                                      "ground_truth"])
def test_loop_each_feedback(tmp_path, fake_llm, feedback):
    script = [answer(BAD_1983A)]
    if feedback == "llm_evaluator":
        script.append("The last element is wrong.")
    script.append(answer(GOOD_1983A))
    fake_llm.script = script
    cfgs = run(tmp_path, fake_llm, feedback, extra=["run.num_steps=3"])
    assert Runner(cfgs).run() == 0
    exp = cfgs.exp_dir
    s = json.loads((exp / "summary.json").read_text())
    assert s["status"] == "done" and s["finish_reason"] == "solved" and len(s["steps"]) == 2
    assert "finish_reason: solved" in (exp / "done.txt").read_text()
    fb = (exp / "step_01" / "feedback.txt").read_text()
    second_prompt = fake_llm.requests[-1]["messages"]
    assert [m["role"] for m in second_prompt] == ["user", "assistant", "user"]
    assert second_prompt[-1]["content"].startswith(fb) and P.REVISE[feedback] in second_prompt[-1]["content"]
    if feedback in ("detailed", "compact"):
        assert "Expected output" in fb and "Checker:" in fb
    if feedback == "compact":
        assert "Mismatched tokens" in fb
    if feedback == "aggregate":
        assert "wrong answer:" in fb and "Input" not in fb
    if feedback == "llm_evaluator":
        assert "The last element is wrong." in fb and (exp / "step_01" / "evaluator.txt").exists()
        assert "#include" in fake_llm.requests[1]["messages"][0]["content"]
    if feedback == "self_reflection":
        assert fb == P.SELF_REFLECTION
    if feedback == "ground_truth":     # the stored editorial, verbatim; never the reference solution
        d = ground_truth_dir("1983A")
        assert fb == "Your code is incorrect. Here is the editorial for this problem:\n\n" + (d / "hint.md").read_text().strip()
        assert (d / "solution.cpp").read_text().strip() not in json.dumps(second_prompt)
    gen = (exp / "step_01" / "generation.txt").read_text()
    assert "INPUT: user" in gen and "REASONING" in gen and "thinking..." in gen
    # done.txt present -> a second invocation exits immediately without touching anything
    n = len(fake_llm.requests)
    assert Runner(cfgs).run() == 0 and len(fake_llm.requests) == n


def summary(cfgs):
    return json.loads((cfgs.exp_dir / "summary.json").read_text())


def done(cfgs):
    return dict(l.split(": ", 1) for l in (cfgs.exp_dir / "done.txt").read_text().splitlines())


@pytest.mark.parametrize("conv", ["steps5_history", "steps5_fresh"])
def test_no_code_mid_loop_retries_last_code(tmp_path, fake_llm, conv):
    # step 1 code (WA) -> step 2 no code -> step 3 re-sends step 2's prompt (conditioned on step 1)
    fake_llm.script = [answer(BAD_1983A), "no code at all", answer(CE_1983A)]
    cfgs = run(tmp_path, fake_llm, "detailed", conv, ["run.num_steps=3"])
    assert Runner(cfgs).run() == 0
    s = summary(cfgs)
    assert s["finish_reason"] == "budget_exhausted"
    assert [x["status"] for x in s["steps"]] == ["judged", "no_code", "compile_error"]
    assert [x["prompt_from_step"] for x in s["steps"]] == [0, 1, 1]
    assert fake_llm.requests[2]["messages"] == fake_llm.requests[1]["messages"]
    assert "no code at all" not in json.dumps(fake_llm.requests[2]["messages"])
    assert not (cfgs.exp_dir / "step_02" / "feedback.txt").exists()
    assert (cfgs.exp_dir / "step_02" / "generation.txt").exists()       # still recorded
    # final result = latest step with code (step 3, compile error), not the no-code step
    d = done(cfgs)
    assert d["final_code_step"] == "3" and d["final_passed"].startswith("0/") and d["last_step_status"] == "compile_error"


def test_no_code_at_last_step_reports_latest_code(tmp_path, fake_llm):
    fake_llm.script = [answer(BAD_1983A), "", "still nothing"]
    cfgs = run(tmp_path, fake_llm, "aggregate", extra=["run.num_steps=3"])
    assert Runner(cfgs).run() == 0
    s, d = summary(cfgs), done(cfgs)
    step1 = s["steps"][0]
    assert d["final_passed"] == f"{step1['passed']}/{step1['total']}" and step1["passed"] > 0
    assert d["final_code_step"] == "1" and d["last_step_status"] == "no_code" and d["steps"] == "3"
    assert s["final"] == {"step": 1, "passed": step1["passed"], "total": step1["total"], "last_step_status": "no_code"}
    assert fake_llm.requests[1]["messages"] == fake_llm.requests[2]["messages"]
    assert [x["prompt_from_step"] for x in s["steps"]] == [0, 1, 1]


def test_no_code_at_step1_retries_initial_prompt(tmp_path, fake_llm):
    fake_llm.script = ["thinking only, no code", answer(GOOD_1983A)]
    cfgs = run(tmp_path, fake_llm, "compact", extra=["run.num_steps=3"])
    assert Runner(cfgs).run() == 0
    s = summary(cfgs)
    assert s["finish_reason"] == "solved" and [x["status"] for x in s["steps"]] == ["no_code", "judged"]
    assert fake_llm.requests[1]["messages"] == fake_llm.requests[0]["messages"]
    assert len(fake_llm.requests[1]["messages"]) == 1 and [x["prompt_from_step"] for x in s["steps"]] == [0, 0]


def test_no_code_single_step_is_done(tmp_path, fake_llm):
    fake_llm.script = ["nothing"]
    cfgs = run(tmp_path, fake_llm, "detailed", "steps1")
    assert Runner(cfgs).run() == 0
    d = done(cfgs)
    assert d["finish_reason"] == "budget_exhausted" and d["final_passed"].startswith("0/")
    assert d["final_code_step"] == "None" and d["last_step_status"] == "no_code"


def test_llm_evaluator_review_reused_on_retry(tmp_path, fake_llm):
    fake_llm.script = [answer(BAD_1983A), "Review: the last element is wrong.", "no code", answer(GOOD_1983A)]
    cfgs = run(tmp_path, fake_llm, "llm_evaluator", extra=["run.num_steps=3"])
    assert Runner(cfgs).run() == 0
    assert summary(cfgs)["finish_reason"] == "solved"
    assert len(fake_llm.requests) == 4                       # agent, reviewer (once), agent, agent
    assert fake_llm.requests[3]["messages"] == fake_llm.requests[2]["messages"]
    assert "the last element is wrong" in fake_llm.requests[3]["messages"][-1]["content"]


def test_preset_without_code_retries_step1(tmp_path, fake_llm):
    fake_llm.script = ["no code in the preset"]
    pre = run(tmp_path, fake_llm, None, "steps1")
    assert Runner(pre).run() == 0 and (pre.exp_dir / "done.txt").exists()
    fake_llm.script = [answer(GOOD_1983A)]
    cfgs = run(tmp_path, fake_llm, "aggregate", "steps5_history_preset", [f"run.preset={pre.exp_dir}"])
    assert Runner(cfgs).run() == 0
    s = summary(cfgs)
    assert [x["source"] for x in s["steps"]] == ["preset", "generated"] and s["finish_reason"] == "solved"
    assert [x["status"] for x in s["steps"]] == ["no_code", "judged"]
    assert fake_llm.requests[1]["messages"] == fake_llm.requests[0]["messages"]   # same prompt as the preset's step 1
    assert [x["prompt_from_step"] for x in s["steps"]] == [None, 0]


def test_preset_requires_done(tmp_path, fake_llm):
    fake_llm.script = [answer(BAD_1983A)]
    pre = run(tmp_path, fake_llm, "detailed", "steps1")
    assert Runner(pre).run() == 0
    (pre.exp_dir / "done.txt").unlink()
    cfgs = run(tmp_path, fake_llm, "aggregate", "steps5_history_preset", [f"run.preset={pre.exp_dir}"])
    assert Runner(cfgs).run() == 1 and "no done.txt" in (cfgs.exp_dir / "error.txt").read_text()
    assert len(fake_llm.requests) == 1


def test_preset_reuses_step1(tmp_path, fake_llm):
    fake_llm.script = [answer(BAD_1983A)]
    pre = run(tmp_path, fake_llm, None, "steps1")         # generic task: --task lcbpro --run steps1
    assert str(pre.exp_dir).endswith("lcbpro/easy/0/none/base/qwen3.8-27b-medium/1/none/0")
    assert Runner(pre).run() == 0 and not (pre.exp_dir / "step_01" / "feedback.txt").exists()
    assert "finish_reason: budget_exhausted" in (pre.exp_dir / "done.txt").read_text()
    fake_llm.script = [answer(GOOD_1983A)]
    cfgs = run(tmp_path, fake_llm, "compact", "steps5_history_preset", [f"run.preset={pre.exp_dir}"])
    assert Runner(cfgs).run() == 0
    s = json.loads((cfgs.exp_dir / "summary.json").read_text())
    assert [x["source"] for x in s["steps"]] == ["preset", "generated"] and s["finish_reason"] == "solved"
    assert len(fake_llm.requests) == 2      # one for the preset run, one for step 2 here
    assert "Mismatched tokens" in (cfgs.exp_dir / "step_01" / "feedback.txt").read_text()   # outputs re-run
    assert (cfgs.exp_dir / "step_01" / "code.cpp").read_text() == (pre.exp_dir / "step_01" / "code.cpp").read_text()


def test_timeouts_none_by_default(tmp_path, fake_llm):
    cfgs = run(tmp_path, fake_llm, "aggregate")
    assert cfgs.model["timeout_s"] is None and cfgs.task["run_timeout_s"] is None
    runner = Runner(cfgs)
    assert runner.deadline is None and runner.call_timeout(None) is None and runner.call_timeout(5) == 5
    fake_llm.script = [answer(GOOD_1983A)]
    fake_llm.delay = 2
    assert runner.run() == 0 and (cfgs.exp_dir / "done.txt").exists()
    # explicit values (and the none / null spellings) still parse
    cfgs = run(tmp_path, fake_llm, "aggregate", extra=["model.timeout_s=30", "task.run_timeout_s=null"])
    assert cfgs.model["timeout_s"] == 30.0 and cfgs.task["run_timeout_s"] is None
    cfgs = run(tmp_path, fake_llm, "aggregate", extra=["model.timeout_s=None"])
    assert cfgs.model["timeout_s"] is None
    for bad in ("model.timeout_s=0", "task.run_timeout_s=-5", "task.run_timeout_s=soon"):
        with pytest.raises(ValueError):
            run(tmp_path, fake_llm, "aggregate", extra=[bad])


def test_timeouts_fail_without_done(tmp_path, fake_llm):
    fake_llm.script = [answer(GOOD_1983A)]
    fake_llm.delay = 3
    cfgs = run(tmp_path, fake_llm, "aggregate", extra=["model.timeout_s=1"])
    assert Runner(cfgs).run() == 1
    exp = cfgs.exp_dir
    assert not (exp / "done.txt").exists() and json.loads((exp / "summary.json").read_text())["finish_reason"] == "llm_timeout"
    fake_llm.script = [answer(GOOD_1983A)]
    cfgs = run(tmp_path, fake_llm, "aggregate", extra=["task.run_timeout_s=1"])
    assert Runner(cfgs).run() == 1
    assert json.loads((cfgs.exp_dir / "summary.json").read_text())["finish_reason"] == "run_timeout"
    # a failed run is restarted from a clean folder
    fake_llm.delay = 0
    fake_llm.script = [answer(GOOD_1983A)]
    (cfgs.exp_dir / "stale.txt").write_text("x")
    cfgs = run(tmp_path, fake_llm, "aggregate")
    assert Runner(cfgs).run() == 0 and not (cfgs.exp_dir / "stale.txt").exists()
    assert not (cfgs.exp_dir / "error.txt").exists()


def test_server_error_is_failure(tmp_path):
    cfgs = resolve("qwen3.8-27b-medium", "lcbpro_aggregate", "steps5_history",
                   ["model.port=1", f"run.runs_root={tmp_path}/runs"])
    assert Runner(cfgs).run() == 1
    assert json.loads((cfgs.exp_dir / "summary.json").read_text())["finish_reason"] == "llm_error"


def test_temp_dirs_cleaned(tmp_path, fake_llm, monkeypatch):
    monkeypatch.setenv("FBLOOP_TMP", str(tmp_path / "tmp"))
    (tmp_path / "tmp").mkdir()
    fake_llm.script = [answer(BAD_1983A), answer(GOOD_1983A)]
    assert Runner(run(tmp_path, fake_llm, "detailed")).run() == 0
    assert os.listdir(tmp_path / "tmp") == []
