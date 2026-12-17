"""Fast tests that need neither the dataset nor an LLM."""
import importlib.util
import json
from pathlib import Path

import pytest

from fbloop.config import parse_overrides, resolve
from fbloop.conversation import Round, build_messages
from fbloop.feedback import AggregateFeedback, CompactFeedback
from fbloop.prompts import load_prompts
from fbloop.tasks.base import COMPILE_ERROR, JUDGED, EvalResult, TestResult
from fbloop.tasks.lcbpro import ground_truth as gt
from fbloop.tasks.lcbpro.editorial_page import parse_page
from fbloop.tasks.lcbpro.bad_tests import good_cases
from fbloop.tasks.lcbpro.extract import extract_longest_cpp_code

P = load_prompts("base", "lcbpro")
_spec = importlib.util.spec_from_file_location("rescore", Path(__file__).parents[1] / "tools" / "rescore.py")
rescore = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rescore)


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


# ---------------------------------------------------------------- bad tests
def test_good_cases():
    assert good_cases("2013F2", list(range(1, 51))) == [c for c in range(1, 51) if c not in (30, 31)]
    assert good_cases("1983A", [1, 2, 3]) == [1, 2, 3]
    with pytest.raises(RuntimeError, match="has no tests"):
        good_cases("2013F2", [1, 2, 3])


def make_run(root, seed, verdicts, steps=1, status="judged"):
    exp = root / "lcbpro/hard/5/none/base/m/1/none" / str(seed)
    (exp / "step_01").mkdir(parents=True)
    tests = [TestResult(i, v, 1, 1, "", "", 1) for i, v in verdicts.items()]
    r = EvalResult(status, sum(v == "OK" for v in verdicts.values()), 50, tests)
    (exp / "step_01/eval.json").write_text(json.dumps(r.to_json()))
    s = {"step": 1, "passed": r.passed, "total": 50, "pass_rate": 0, "verdicts": r.verdicts}
    (exp / "summary.json").write_text(json.dumps({"finish_reason": "budget_exhausted", "steps": [s] * steps,
        "num_steps": steps, "problem": {"problem_id": "2013F2", "n_tests": 50}, "final": {"passed": r.passed, "total": 50}}))
    (exp / "done.txt").write_text(f"finish_reason: budget_exhausted\nsolved: False\nsteps: 1\nfinal_passed: {r.passed}/50\n")
    (exp / "config.yaml").write_text("task: {feedback: none}\n")
    return exp


def test_rescore(tmp_path):
    ok = {i: "OK" for i in range(1, 51)}
    good = make_run(tmp_path, 0, {**ok, 30: "WA", 31: "WA"})
    bad = make_run(tmp_path, 1, {**ok, 30: "WA", 7: "TLE"})
    ce = make_run(tmp_path, 2, {}, status="compile_error")
    multi = make_run(tmp_path, 3, {**ok, 30: "WA"}, steps=2)
    old = json.loads((ce / "summary.json").read_text())              # the oldest runs have no "final"
    del old["final"]
    (ce / "summary.json").write_text(json.dumps(old))
    before = {p: p.read_text() for p in tmp_path.rglob("*") if p.is_file()}
    rescore.main(["--runs-root", str(tmp_path)])                    # preview writes nothing
    assert before == {p: p.read_text() for p in tmp_path.rglob("*") if p.is_file()}
    for _ in range(2):                                              # the second pass is a no-op
        rescore.main(["--runs-root", str(tmp_path), "--apply"])
        assert "solved: True" in (good / "done.txt").read_text() and "final_passed: 48/48" in (good / "done.txt").read_text()
        assert json.loads((good / "summary.json").read_text())["finish_reason"] == "solved"
        assert EvalResult.from_json(json.loads((good / "step_01/eval.json").read_text())).all_passed
        assert "solved: False" in (bad / "done.txt").read_text() and "final_passed: 47/48" in (bad / "done.txt").read_text()
        assert "final_passed: 0/48" in (ce / "done.txt").read_text()
        assert (good / "before_rescore/eval.json").read_text() == before[good / "step_01/eval.json"]
    assert all(p.read_text() == t for p, t in before.items() if multi in p.parents)


# ---------------------------------------------------------------- ground truth
def test_ground_truth_requires_hint(tmp_path, monkeypatch):
    monkeypatch.setattr(gt, "ground_truth_dir", lambda pid: tmp_path / pid)
    args = ("qwen3.8-27b-medium", "lcbpro_ground_truth", "steps5_fresh")
    with pytest.raises(FileNotFoundError, match="no ground-truth hint for 1983A .*missing"):
        resolve(*args)
    with pytest.raises(FileNotFoundError):                     # also when selected by an override
        resolve(args[0], "lcbpro_detailed", args[2], ["task.feedback=ground_truth"])
    (tmp_path / "1983A").mkdir()
    (tmp_path / "1983A" / "hint.md").write_text(" \n")
    with pytest.raises(FileNotFoundError, match="empty"):
        resolve(*args)
    (tmp_path / "1983A" / "hint.md").write_text("Use {braces} and $a_i$.\n")
    assert resolve(*args).task_path == "lcbpro/easy/0/ground_truth/base"
    resolve(args[0], "lcbpro_detailed", args[2])               # other feedback types need no hint
    assert gt.read_hint({"problem_id": "1983A"}) == "Use {braces} and $a_i$."


def test_drop_hints():
    assert gt.drop_hints("Hint 1\nparity\nHint 2\nrange\nSolution\nDo it.\nProof\nP") == "Solution\nDo it.\nProof\nP"
    for text in ("Hint 1\nparity\nHint 2\nrange", "Read the hints.\nSolution by DP", "Just do it."):
        assert gt.drop_hints(text) == text                     # hints only, or no hint sections: unchanged


def test_parse_saved_editorial_page():
    def spoiler(title, body):
        return f'<div class="spoiler"><b class="spoiler-title">{title}</b><div class="spoiler-content">{body}</div></div>'
    math = ('<span class="MathJax_Preview"></span><span class="MathJax"><nobr><span>n2</span></nobr></span>'
            '<script type="math/tex" id="m">a \\lt n^2</script>')
    link = '<p><a href="https://codeforces.com/contest/{0}/problem/{1}">{0}{1} - Some Title</a></p>'
    page = ('<a href="/contest/9/problem/Z">9Z - menu</a><div class="ttypography"><p>Intro</p>'
            + link.format(1, "A") + "<p>Author: someone</p><p>First Blood: x at 00:01</p>" + spoiler("Hint 1", "<p>secret</p>")
            + spoiler("Solution", f"<p>If {math}, stop &amp; go.</p><ul><li><p>x</p></li><li>y</li></ul><p>See 1B too.</p>"
                      + spoiler("Why?", "<p>Because.</p>"))
            + spoiler("Rate the Problem", "<p>Good: 3</p>")
            + spoiler("Code (C++)", "<pre><code>int main(){}</code></pre>")
            + link.format(1, "B2") + spoiler("Hint 1", "<p>only a hint</p>") + spoiler("Implementation", "<pre>x</pre>")
            + '</div><div class="ttypography"><p>a comment</p></div>')
    texts, warnings = parse_page(page)
    assert {pid: t["title"] for pid, t in texts.items()} == {"1A": "Some Title", "1B2": "Some Title"}
    assert {pid: t["editorial"] for pid, t in texts.items()} == {"1A": "Solution\nIf $a \\lt n^2$, stop & go.\n• x\n• y\nSee 1B too.\nWhy?\nBecause.",
                     "1B2": "Hint 1\nonly a hint"}
    assert warnings == []
    texts, warnings = parse_page('<div class="ttypography">' + link.format(1, "A") + '<p>Tutorial is loading...</p><img src="a.png"></div>')
    assert len(warnings) == 2
    # "A, B" headings share the text; remarks outside the solution and placeholders are left out
    page = ('<div class="ttypography">' + link.format(1, "A")[:-4] + ", " + link.format(1, "B")[3:] + "<p>Sorry for the limits.</p>"
            + spoiler("Solution", "<ul><li><ul><li>x</li></ul></li></ul>") + link.format(1, "C") + "<p>TBA</p></div>")
    texts, warnings = parse_page(page)
    assert {pid: t["editorial"] for pid, t in texts.items()} == {"1A": "Solution\n• x", "1B": "Solution\n• x", "1C": ""}
    assert len(warnings) == 2 and all("Sorry for the limits." in w for w in warnings)
    page = '<!-- saved from url=(0039)https://codeforces.com/topic/7/en2 --><a href="/topic/7/en20">x</a><a href="/topic/8/en30">y</a>'
    assert parse_page(page)[1] == ["outdated page: revision 2 of 20; save https://codeforces.com/topic/7/en20"]
    # hints (and their answers) stay only if the solution refers to them
    hints = spoiler("Hint 1", "<p>h</p>") + spoiler("Answer to Hint 1", "<p>a</p>")
    for solution, want in (("(Read the hints.) DP.", "Hint 1\nh\nAnswer to Hint 1\na\nSolution\n(Read the hints.) DP."),
                           ("DP.", "Solution\nDP.")):
        page = '<div class="ttypography">' + link.format(1, "A") + hints + spoiler("Solution", f"<p>{solution}</p>") + "</div>"
        assert parse_page(page)[0]["1A"]["editorial"] == want
    # a "Solution" that is just a code block is code, so the text (or else the hints) is kept; code amid text is reported
    code = spoiler("Solution (x)", "<pre>int main() {\n}</pre>")
    for body, want, n in ((spoiler("Tutorial", "<p>DP.</p>") + code, "Tutorial\nDP.", 0), (code, "Hint 1\nh\nAnswer to Hint 1\na", 0),
                          (spoiler("Solution", "<p>So:</p><pre>a\n  b</pre>"), "Solution\nSo:\na\n  b", 1)):
        texts, warnings = parse_page('<div class="ttypography">' + link.format(1, "A") + hints + body + "</div>")
        assert texts["1A"]["editorial"] == want and len(warnings) == n


def test_build_hint_prepends_referenced_editorial():
    eds = {"2035G1": {"title": "Go (Easy)", "editorial": "E1"}, "2035G2": {"title": "Go (Hard)", "editorial": "E2"}}
    assert gt.build_hint("2035G2", eds) == "## G1. Go (Easy)\n\nE1\n\n## G2. Go (Hard)\n\nE2"
    assert gt.build_hint("2035G1", eds) == "E1" and gt.build_hint("1988A", eds) is None
    with pytest.raises(RuntimeError):
        gt.build_hint("2035G2", {"2035G2": eds["2035G2"]})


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
