"""The step-1 sweeper against two fake vLLM servers (needs problems easy/0 and easy/1 downloaded)."""
import json
import subprocess
import sys
from pathlib import Path

from conftest import GOOD_1983A, FakeVLLM, answer, have_problem
import pytest

from fbloop.tasks.lcbpro.ground_truth import ground_truth_dir
from fbloop.tasks.lcbpro.task import load_problems

ROOT = Path(__file__).resolve().parent.parent
pytestmark = pytest.mark.skipif(not (have_problem("1983A") and have_problem("1983B")),
                                reason="needs 1983A and 1983B")


def test_sweep_two_servers(tmp_path):
    a, b = FakeVLLM(), FakeVLLM()
    try:
        for f in (a, b):
            f.script = [answer(GOOD_1983A)] * 20      # 1983A solved, 1983B (easy/1) gets the wrong program
        cmd = [sys.executable, str(ROOT / "tools" / "sweep_step1.py"), "--model", "qwen3.8-27b-medium", "--difficulties", "easy", "--indices", "0-1",
               "--seeds", "0-2", "--ports", str(a.port), str(b.port), "--per-port", "2", "--stagger", "0",
               "--name", "t", "--set", f"run.runs_root={tmp_path}/runs"]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
        assert r.returncode == 0, r.stdout + r.stderr
        done = sorted(tmp_path.glob("runs/lcbpro/easy/*/none/base/qwen3.8-27b-medium/1/none/*/done.txt"))
        assert len(done) == 6
        recs = [json.loads(l) for l in (tmp_path / "runs/_sweeps/t/jobs.jsonl").read_text().splitlines()]
        assert len(recs) == 6 and {r["port"] for r in recs} == {a.port, b.port}
        assert len(a.requests) + len(b.requests) == 6
        # rerun: everything is done, nothing dispatched
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        assert "6 already done, 0 to run" in r.stdout and len(a.requests) + len(b.requests) == 6
    finally:
        a.close(), b.close()


def _sweeper_module():
    import importlib.util
    spec = importlib.util.spec_from_file_location("sweep", ROOT / "tools" / "sweep.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["sweep"] = mod                   # dataclasses look the module up there
    spec.loader.exec_module(mod)
    return mod


def test_parse_load():
    text = ('# HELP vllm:num_requests_running Number of requests in model execution batches.\n'
            '# TYPE vllm:num_requests_running gauge\n'
            'vllm:num_requests_running{engine="0",model_name="Qwen3.8-27B"} 10.0\n'
            'vllm:num_requests_waiting{engine="0",model_name="Qwen3.8-27B"} 2.0\n'
            'vllm:num_requests_waiting_by_reason{engine="0",model_name="Qwen3.8-27B",reason="capacity"} 2.0\n'
            'vllm:kv_cache_usage_perc{engine="0",model_name="Qwen3.8-27B"} 0.84\n')
    assert _sweeper_module().parse_load(text) == 12


def test_sweep_max_load_waits_for_capacity(tmp_path):
    """--max-load: nothing is dispatched while other clients fill the server; jobs start once it frees up."""
    import time
    a = FakeVLLM()
    try:
        a.script = [answer(GOOD_1983A)] * 10
        a.load = 2                                     # e.g. a draining sweep with 2 requests left
        cmd = [sys.executable, str(ROOT / "tools" / "sweep_step1.py"), "--model", "qwen3.8-27b-medium",
               "--difficulties", "easy", "--indices", "0", "--seeds", "0-1", "--ports", str(a.port),
               "--per-port", "2", "--stagger", "0", "--max-load", "2", "--load-poll", "0.2", "--settle", "0.5",
               "--name", "t", "--set", f"run.runs_root={tmp_path}/runs"]
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        time.sleep(4)
        assert p.poll() is None and a.requests == []   # held back
        a.load = 1                                     # one slot frees up
        out, _ = p.communicate(timeout=600)
        assert p.returncode == 0, out
        assert len(a.requests) == 2
        assert len(list(tmp_path.glob("runs/lcbpro/easy/0/none/base/qwen3.8-27b-medium/1/none/*/done.txt"))) == 2
    finally:
        a.close()


def test_sweep_feedbacks_with_presets(tmp_path):
    """--feedbacks + --preset: step 1 comes from the matching step-1 run; pairs without a finished preset are left out."""
    a = FakeVLLM()
    try:
        a.script = [answer(GOOD_1983A)] * 20          # 1983A (easy/0) solved; 1983B (easy/1) never solved
        base = [sys.executable, str(ROOT / "tools" / "sweep.py"), "--model", "qwen3.8-27b-medium",
                "--difficulties", "easy", "--indices", "0-1", "--ports", str(a.port), "--per-port", "2",
                "--stagger", "0", "--set", f"run.runs_root={tmp_path}/runs"]
        r = subprocess.run(base + ["--task", "lcbpro", "--run", "steps1", "--seeds", "0", "--name", "s1"],
                           capture_output=True, text=True, timeout=600)
        assert r.returncode == 0, r.stdout + r.stderr
        assert len(a.requests) == 2
        preset = f"{tmp_path}/runs/lcbpro/{{difficulty}}/{{index}}/none/base/{{model_path}}/1/none/{{seed}}"
        cmd = base + ["--feedbacks", "compact", "--run", "steps16_fresh_preset", "--seeds", "0-1", "--order", "seed",
                      "--preset", preset, "--name", "seq", "--set", f"run.runs_root={tmp_path}/runs", "run.num_steps=3"]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
        assert r.returncode == 0, r.stdout + r.stderr
        assert "2 jobs left out: preset has no done.txt" in r.stdout      # seed 1 has no step-1 runs
        assert "1 jobs have a solved preset" in r.stdout                  # easy/0 runs offline
        out = tmp_path / "runs/lcbpro/easy/{}/compact/base/qwen3.8-27b-medium/3/fresh_preset/0"
        s0 = json.loads((Path(str(out).format(0)) / "summary.json").read_text())
        s1 = json.loads((Path(str(out).format(1)) / "summary.json").read_text())
        assert s0["finish_reason"] == "solved" and [s["source"] for s in s0["steps"]] == ["preset"]
        assert s1["finish_reason"] == "budget_exhausted"
        assert [s["source"] for s in s1["steps"]] == ["preset", "generated", "generated"]
        assert len(a.requests) == 2 + 2                # only easy/1 generates (steps 2 and 3)
        names = {json.loads(l)["job"] for l in (tmp_path / "runs/_sweeps/seq/jobs.jsonl").read_text().splitlines()}
        assert names == {"compact_easy_0_s0", "compact_easy_1_s0"}
    finally:
        a.close()


def test_sweep_leaves_out_problems_without_hint(tmp_path):
    """ground_truth: problems without a hint are left out and listed; the others run."""
    has_hint = {i: (ground_truth_dir(p["problem_id"]) / "hint.md").exists()
                for (d, i), p in load_problems().items() if d == "easy"}
    none = next((i for i, h in sorted(has_hint.items()) if not h), None)      # any problem without a hint
    if not has_hint[0] or none is None:
        pytest.skip("needs a hint for easy/0 and an easy problem without one")
    a = FakeVLLM()
    try:
        a.script = [answer(GOOD_1983A)] * 5
        base = [sys.executable, str(ROOT / "tools" / "sweep.py"), "--model", "qwen3.8-27b-medium",
                "--feedbacks", "ground_truth", "--run", "steps5_fresh", "--difficulties", "easy", "--seeds", "0-1",
                "--ports", str(a.port), "--per-port", "2", "--stagger", "0", "--set", f"run.runs_root={tmp_path}/runs"]
        r = subprocess.run(base + ["--indices", f"0,{none}", "--name", "gt"], capture_output=True, text=True, timeout=600)
        assert r.returncode == 0, r.stdout + r.stderr
        assert f"2 jobs left out: no ground-truth hint for 1 problems: easy/{none}" in r.stdout
        assert len(list(tmp_path.glob("runs/lcbpro/easy/0/ground_truth/**/done.txt"))) == 2 and len(a.requests) == 2
        assert not (tmp_path / f"runs/lcbpro/easy/{none}").exists()
        r = subprocess.run(base + ["--indices", str(none), "--name", "none"], capture_output=True, text=True, timeout=60)
        assert r.returncode != 0 and "2 because their problem has no ground-truth hint" in r.stderr
    finally:
        a.close()
