"""Re-score finished single-step lcbpro runs without the known-bad tests (src/fbloop/tasks/lcbpro/bad_tests.yaml).

    python tools/rescore.py            # preview
    python tools/rescore.py --apply    # rewrite eval.json, summary.json and done.txt

Only drops saved verdicts: no model calls, no judging. The originals are kept in <run>/before_rescore/. Runs that are
already re-scored are left alone. Multi-step runs are only reported: later steps saw feedback based on the bad tests,
so they need a rerun, not a re-score.
"""
from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

import yaml

from fbloop.loop import BUDGET, SOLVED, _write_json
from fbloop.paths import REPO_ROOT
from fbloop.tasks.base import EvalResult
from fbloop.tasks.lcbpro.bad_tests import LIST, load_bad_tests


def rescore(exp: Path, bad: frozenset[int], apply: bool) -> str:
    summary = json.loads((exp / "summary.json").read_text())
    ev_path = exp / "step_01" / "eval.json"
    old = json.loads(ev_path.read_text())
    if "rescored" in summary:
        return "already re-scored"
    r = EvalResult.from_json(old)
    r.tests = [t for t in r.tests if t.id not in bad]
    r.total = old["total"] - len(bad)
    r.passed = r.verdicts.get("OK", 0)
    if r.tests and len(r.tests) != r.total:
        raise RuntimeError(f"{exp}: {len(r.tests)} verdicts for {r.total} tests")
    reason = SOLVED if r.all_passed else BUDGET
    change = f"{old['passed']}/{old['total']} -> {r.passed}/{r.total} {reason if reason != summary['finish_reason'] else ''}"
    if not apply:
        return change

    step = summary["steps"][0]
    step.update(passed=r.passed, total=r.total, pass_rate=round(r.passed / r.total, 4), verdicts=r.verdicts)
    if "final" in summary:                            # absent in the oldest runs
        summary["final"].update(passed=r.passed, total=r.total)
    summary["problem"]["n_tests"] = r.total
    summary.update(finish_reason=reason, rescored={"dropped_tests": sorted(bad), "list": str(LIST.relative_to(REPO_ROOT))})
    new = {"finish_reason": reason, "solved": str(reason == SOLVED), "final_passed": f"{r.passed}/{r.total}"}
    done = [line.split(": ", 1) for line in (exp / "done.txt").read_text().splitlines()]
    backup = exp / "before_rescore"
    backup.mkdir()
    for p in (ev_path, exp / "summary.json", exp / "done.txt"):
        shutil.copy2(p, backup / p.name)
    _write_json(ev_path, r.to_json())
    (exp / "done.txt").write_text("".join(f"{k}: {new.get(k, v)}\n" for k, v in done))
    _write_json(exp / "summary.json", summary)        # last: carries the "rescored" mark
    return change


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--runs-root", type=Path, default=REPO_ROOT / "runs")
    ap.add_argument("--apply", action="store_true", help="write the changes (default: preview only)")
    a = ap.parse_args(argv)
    bad = load_bad_tests()
    n = multi = 0
    for done in sorted((a.runs_root / "lcbpro").rglob("done.txt")):
        exp = done.parent
        if exp.name == "before_rescore":
            continue
        summary = json.loads((exp / "summary.json").read_text())
        pid = summary["problem"]["problem_id"]
        cfg = yaml.safe_load((exp / "config.yaml").read_text())
        if pid not in bad or "skip_bad_tests" in cfg["task"]:      # runs made since the filter exists chose for themselves
            continue
        if len(summary["steps"]) != 1 or summary["num_steps"] != 1:
            multi += 1
            print(f"NEEDS RERUN {exp.relative_to(a.runs_root)}")
            continue
        n += 1
        print(f"{exp.relative_to(a.runs_root)}: {rescore(exp, bad[pid], a.apply)}")
    print(f"{n} single-step runs {'processed' if a.apply else '(preview, nothing written)'}; {multi} multi-step runs need a rerun")


if __name__ == "__main__":
    main()
