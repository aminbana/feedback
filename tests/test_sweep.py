"""The step-1 sweeper against two fake vLLM servers (needs problems easy/0 and easy/1 downloaded)."""
import json
import subprocess
import sys
from pathlib import Path

from conftest import GOOD_1983A, FakeVLLM, answer, have_problem
import pytest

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
    spec = importlib.util.spec_from_file_location("sweep_step1", ROOT / "tools" / "sweep_step1.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["sweep_step1"] = mod                   # dataclasses look the module up there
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
