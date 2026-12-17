"""Ground-truth material for LiveCodeBench Pro: human-written editorials (hints) + accepted C++ solutions.

    python tools/fetch_ground_truth.py                                  # first 20 problems of each difficulty
    python tools/fetch_ground_truth.py --difficulties hard --indices 20-61

Layout: data/lcbpro/ground_truth/<problem_id>/
    hint.md        the editorial, exactly as the agent sees it (feedback type ground_truth); absent = not found,
                   and ground_truth runs of that problem are rejected. More can be
                   added from saved pages (tools/import_editorial_page.py) or by hand.
    solution.cpp   an accepted contestant submission that passes all local tests (reference only, never shown)
    meta.json      where both came from, plus known gaps in the editorial

Sources (public, CC-BY-4.0, pinned revisions): open-r1/codeforces (official editorials scraped from Codeforces)
and open-r1/codeforces-submissions. The editorial text is verbatim except for the math delimiter ($$$ -> $, as in
the statements) and "Hint N" sections, which are dropped when a "Solution" section follows them. This script never writes or
completes text with a model; the exceptions, 1990A-D (official editorial is a video), were written by Claude on request
and are marked as such in meta.json (hint.kind). Existing files are kept unless --force is given.
"""
from __future__ import annotations

import argparse
import json
import re
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fbloop.tasks.base import MissingHint
from fbloop.tasks.lcbpro.prepare import DIFFICULTIES, lcb_root

EDITORIALS_REPO = "open-r1/codeforces"
EDITORIALS_REV = "fbe3f6e903ee854eec2e69e9d96d0306cde59baf"
SUBMISSIONS_REPO = "open-r1/codeforces-submissions"

# Editorials that start from another problem's editorial: that one is put in front, each under its own heading.
BUILDS_ON = {"1993F2": "1993F1", "1995E2": "1995E1", "2013F2": "2013F1",
             "2027E2": "2027E1", "2035G2": "2035G1"}
# Editorials that refer to text the source does not contain (recorded in meta.json, not filled in).
GAPS = {
    "1994E": "refers to hints ('see hints') that are missing from the source",
    "2006F": "starts with 'Read the hints', but the hints (and one inline formula) are missing from the source",
}


def ground_truth_dir(pid: str) -> Path:
    return lcb_root() / "ground_truth" / pid


def read_hint(problem: dict) -> str:
    """The hint of a problem record; raises MissingHint if there is none."""
    path = ground_truth_dir(problem["problem_id"]) / "hint.md"
    text = path.read_text().strip() if path.exists() else ""
    if not text:
        raise MissingHint(
            f"no ground-truth hint for {problem['problem_id']} (lcbpro {problem['difficulty']}/{problem['index']}): "
            f"{path} is {'empty' if path.exists() else 'missing'}")
    return text


# -------------------------------------------------------------------- download
def _parquet(fs, repo: str, rev: str, name: str):
    import pyarrow.parquet as pq
    return pq.ParquetFile(fs.open(f"datasets/{repo}@{rev}/{name}"))


def _files(repo: str, rev: str, prefix: str) -> list[str]:
    from huggingface_hub import HfApi
    return sorted(f for f in HfApi().list_repo_files(repo, repo_type="dataset", revision=rev)
                  if f.startswith(prefix) and f.endswith(".parquet"))


def fetch_editorials(pids: set[str]) -> dict[str, dict]:
    """problem id -> {title, editorial} for the problems that have one."""
    from huggingface_hub import HfFileSystem
    fs = HfFileSystem()
    out = {}
    for name in _files(EDITORIALS_REPO, EDITORIALS_REV, "data/"):
        for r in _parquet(fs, EDITORIALS_REPO, EDITORIALS_REV, name).read(columns=["id", "title", "editorial"]).to_pylist():
            pid = r["id"].replace("/", "")
            if pid in pids and (r["editorial"] or "").strip():
                out[pid] = {"title": r["title"], "editorial": drop_hints(r["editorial"].strip().replace("$$$", "$"))}
    return out


def fetch_submissions(pids: set[str], rev: str) -> dict[str, list[dict]]:
    """problem id -> accepted C++ submissions, oldest first."""
    from huggingface_hub import HfFileSystem
    fs = HfFileSystem()
    out: dict[str, dict[str, dict]] = {}

    def scan(name: str, wanted: set[str]) -> list[dict]:
        pf, rows = _parquet(fs, SUBMISSIONS_REPO, rev, name), []
        for g in range(pf.num_row_groups):
            ids = pf.read_row_group(g, columns=["problem_id"])["problem_id"].to_pylist()
            hits = [i for i, x in enumerate(ids) if (x or "").replace("/", "") in wanted]
            if hits:
                rows += pf.read_row_group(g, columns=["problem_id", "submission_id", "programmingLanguage", "verdict",
                                                      "source"]).take(hits).to_pylist()
        return rows

    for prefix in ("selected_accepted/", "data/"):       # the small curated subset first, the full set for the rest
        wanted = pids - set(out)
        if not wanted:
            break
        with ThreadPoolExecutor(8) as ex:
            for rows in ex.map(lambda f: scan(f, wanted), _files(SUBMISSIONS_REPO, rev, prefix)):
                for r in rows:
                    if r["verdict"] == "OK" and "C++" in (r["programmingLanguage"] or "") and r["source"]:
                        out.setdefault(r["problem_id"].replace("/", ""), {})[r["submission_id"]] = r
    return {pid: sorted(d.values(), key=lambda r: int(r["submission_id"])) for pid, d in out.items()}


# -------------------------------------------------------------------- build
def drop_hints(text: str) -> str:
    """Remove the "Hint N" sections that precede a "Solution" section; without a solution the hints are kept."""
    return re.sub(r"^Hint(?: \d+)?[ \t]*\n.*?(?=^Solution[ \t]*$)", "", text, flags=re.M | re.S)


def build_hint(pid: str, editorials: dict[str, dict]) -> str | None:
    if pid not in editorials:
        return None
    base = BUILDS_ON.get(pid)
    if base is None:
        return editorials[pid]["editorial"]
    if base not in editorials:
        raise RuntimeError(f"{pid} builds on the editorial of {base}, which was not found")
    return "\n\n".join(f"## {p[4:]}. {editorials[p]['title']}\n\n{editorials[p]['editorial']}" for p in (base, pid))


def pick_solution(problem: dict, subs: list[dict]) -> tuple[dict | None, list[str]]:
    """The first submission that passes all local tests, and one line per attempt."""
    from fbloop.tasks.lcbpro.task import LCBProTask
    tried = []
    cfg = {**LCBProTask.DEFAULTS, "difficulty": problem["difficulty"], "index": problem["index"]}
    for s in subs:
        with tempfile.TemporaryDirectory(prefix="fbloop-gt-") as tmp:
            r = LCBProTask(cfg, None, Path(tmp)).evaluate(s["source"], Path(tmp) / "sol")
        tried.append(f"{s['submission_id']}: {r.status} {r.passed}/{r.total} {r.verdicts}")
        if r.all_passed:
            return {**s, "tests_passed": r.passed, "max_time_ms": max(t.time_ms for t in r.tests)}, tried
    return None, tried


def parse_indices(items: list[str]) -> list[int]:
    out = []
    for it in items:
        a, _, b = it.partition("-")
        out += range(int(a), int(b or a) + 1)
    return out


def main(argv: list[str] | None = None) -> None:
    from huggingface_hub import HfApi

    from fbloop.tasks.lcbpro.task import get_problem
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--difficulties", nargs="+", default=list(DIFFICULTIES), choices=DIFFICULTIES)
    ap.add_argument("--indices", nargs="+", default=["0-19"], help="e.g. 0-19 25")
    ap.add_argument("--jobs", type=int, default=6, help="problems judged in parallel (4 test processes each)")
    ap.add_argument("--force", action="store_true", help="overwrite existing files (also hand-written hints)")
    a = ap.parse_args(argv)

    problems = [get_problem(d, i) for d in a.difficulties for i in parse_indices(a.indices)]
    pids = {p["problem_id"] for p in problems}
    rev = HfApi().dataset_info(SUBMISSIONS_REPO).sha
    editorials = fetch_editorials(pids | {BUILDS_ON[p] for p in pids if p in BUILDS_ON})
    subs = fetch_submissions(pids, rev)

    def one(p: dict) -> tuple[dict, bool, bool, list[str]]:
        pid = p["problem_id"]
        d = ground_truth_dir(pid)
        d.mkdir(parents=True, exist_ok=True)
        meta_path, hint_path, sol_path = d / "meta.json", d / "hint.md", d / "solution.cpp"
        meta = json.loads(meta_path.read_text()) if meta_path.exists() else {}
        meta.update(problem_id=pid, difficulty=p["difficulty"], index=p["index"], title=p["title"], link=p["link"])
        hint = build_hint(pid, editorials)
        if hint and (a.force or not hint_path.exists()):
            hint_path.write_text(hint + "\n")
            meta["hint"] = {"source": f"https://huggingface.co/datasets/{EDITORIALS_REPO}", "revision": EDITORIALS_REV,
                            "kind": "official Codeforces editorial", "problems": [x for x in (BUILDS_ON.get(pid), pid) if x],
                            "known_gaps": GAPS.get(pid)}
        tried: list[str] = []
        if a.force or not sol_path.exists():
            sol, tried = pick_solution(p, subs.get(pid, []))
            if sol:
                sol_path.write_text(sol["source"])
                meta["solution"] = {
                    "source": f"https://huggingface.co/datasets/{SUBMISSIONS_REPO}", "revision": rev,
                    "kind": "accepted contestant submission (not the authors' code)",
                    "submission_id": sol["submission_id"], "language": sol["programmingLanguage"],
                    "local_tests_passed": sol["tests_passed"], "max_time_ms": sol["max_time_ms"]}
        meta.setdefault("hint", None)
        meta.setdefault("solution", None)
        meta_path.write_text(json.dumps(meta, indent=1, ensure_ascii=False) + "\n")
        return p, hint_path.exists(), sol_path.exists(), tried

    with ThreadPoolExecutor(a.jobs) as ex:
        results = list(ex.map(one, problems))
    for p, has_hint, has_sol, tried in results:
        print(f"{p['difficulty']:6} {p['index']:3} {p['problem_id']:7} hint={'yes' if has_hint else 'MISSING'} "
              f"solution={'yes' if has_sol else 'MISSING'}  {' | '.join(tried)}")
    print(f"hints {sum(r[1] for r in results)}/{len(results)}, solutions {sum(r[2] for r in results)}/{len(results)}")
