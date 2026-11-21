"""Download and prepare LiveCodeBench Pro (problems + test cases + testlib checkers).

    python tools/prepare_lcbpro.py                 # everything (~15 GB of zips, extracted to data/lcbpro)
    python tools/prepare_lcbpro.py --only 2053B    # a few problems, for testing
    python tools/prepare_lcbpro.py --index-only    # just rebuild problems.jsonl / index.csv

Both HF datasets are gated: accept their terms on huggingface.co and `huggingface-cli login` first.

Selection: union of all splits (one record per problem_id), minus interactive problems, minus
problems without a test-case zip. Within each difficulty, problems are sorted by
(contest number, problem letter) and numbered 0, 1, 2, ... This depends only on the pinned
dataset revisions below, so indices are identical on every machine.
"""
from __future__ import annotations

import argparse
import csv
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import yaml

from fbloop.paths import data_root

PROBLEMS_REPO = "QAQAQAQAQ/LiveCodeBench-Pro"
PROBLEMS_REV = "adebffce047dddb7768a86bace6aea4f7425e3bc"
TESTS_REPO = "QAQAQAQAQ/LiveCodeBench-Pro-Testcase"
TESTS_REV = "5257736c0a4e30ba0949d41c56a257c323d9c600"
# testlib.h used by the official judge (YanagiOrigami/LightCPVerifier, include/testlib.h, testlib 0.9.41)
TESTLIB_URL = ("https://raw.githubusercontent.com/YanagiOrigami/LightCPVerifier/"
               "f6637f470f7c3d7d879986dc6ee057cdc5e7b0ac/include/testlib.h")
CHECKER_COMPILE = ["g++", "-O2", "-pipe", "-std=gnu++17"]          # official checker flags (+ -I include)

DIFFICULTIES = ("easy", "medium", "hard")
_MEMBER_RE = re.compile(r"^(checker\.cpp|config\.yaml|testdata/[A-Za-z0-9_.\-]+\.(in|ans|out))$")


def lcb_root() -> Path:
    return data_root() / "lcbpro"


def is_interactive(statement: str) -> bool:
    # 40 statements have an "### Interaction" section; 2111G instead says "Technically, this is an interactive problem."
    return bool(re.search(r"^#+\s*Interaction\s*$", statement, re.M)
                or re.search(r"interactive problem", statement, re.I))


def sort_key(pid: str):
    m = re.match(r"(\d+)(.*)", pid)
    return (int(m.group(1)), m.group(2)) if m else (10**9, pid)


def load_problem_rows() -> dict[str, dict]:
    import pyarrow.parquet as pq
    from huggingface_hub import snapshot_download

    snap = snapshot_download(PROBLEMS_REPO, repo_type="dataset", revision=PROBLEMS_REV, allow_patterns=["data/*.parquet"])
    rows: dict[str, dict] = {}
    for f in sorted(glob.glob(f"{snap}/data/*.parquet")):
        split = Path(f).name.split("-")[0]
        for r in pq.read_table(f).to_pylist():
            pid = r["problem_id"]
            if pid in rows:
                old = rows[pid]
                for k, v in r.items():
                    if old[k] != v:
                        raise RuntimeError(f"{pid}: field {k} differs between splits")
                old["splits"].append(split)
            else:
                rows[pid] = {**r, "splits": [split]}
    return rows


def build_index(rows: dict[str, dict], zip_ids: set[str]) -> list[dict]:
    kept = [r for pid, r in rows.items() if pid in zip_ids and not is_interactive(r["problem_statement"])]
    out = []
    for diff in DIFFICULTIES:
        for i, r in enumerate(sorted((r for r in kept if r["difficulty"] == diff), key=lambda r: sort_key(r["problem_id"]))):
            out.append({
                "difficulty": diff, "index": i, "problem_id": r["problem_id"], "title": r["problem_title"],
                "link": r["link"], "time_limit_ms": int(r["time_limit"]), "memory_limit_mb": int(r["memory_limit"]),
                "splits": sorted(r["splits"]), "statement": r["problem_statement"],
            })
    unknown = {r["difficulty"] for r in kept} - set(DIFFICULTIES)
    if unknown:
        raise RuntimeError(f"unknown difficulties: {unknown}")
    return out


def write_index(problems: list[dict]) -> None:
    root = lcb_root()
    root.mkdir(parents=True, exist_ok=True)
    with open(root / "problems.jsonl", "w") as f:
        for p in problems:
            f.write(json.dumps(p, ensure_ascii=False) + "\n")
    new_csv = root / "index.csv.new"
    with open(new_csv, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["difficulty", "index", "problem_id", "title", "time_limit_ms", "memory_limit_mb", "splits"])
        for p in problems:
            w.writerow([p["difficulty"], p["index"], p["problem_id"], p["title"], p["time_limit_ms"],
                        p["memory_limit_mb"], " ".join(p["splits"])])
    old_csv = root / "index.csv"
    if old_csv.exists() and old_csv.read_text() != new_csv.read_text():
        print(f"WARNING: {old_csv} (committed) differs from the rebuilt index; keeping the rebuilt one. "
              "Check `git diff` before running experiments.", file=sys.stderr)
    new_csv.replace(old_csv)


def parse_cases(cfg: dict) -> list[int]:
    """Case numbers exactly as the official judge (LightCPVerifier) enumerates them."""
    if (cfg.get("input_prefix") or "") != "" or (cfg.get("output_prefix") or "") != "" \
            or (cfg.get("input_suffix") or ".in") != ".in" or (cfg.get("output_suffix") or ".ans") != ".ans":
        raise ValueError(f"unexpected file naming in config.yaml: {cfg}")
    cases, cur = [], 1
    for st in cfg["subtasks"]:
        if "n_cases" in st:
            cases += list(range(cur, cur + int(st["n_cases"])))
            cur += int(st["n_cases"])
        else:
            for c in st["cases"]:
                cases.append(int(Path(c["input"]).stem))
    return cases


def fetch_problem(pid: str, keep_zip: bool) -> str:
    """Download + safely extract one zip into data/lcbpro/problems/<pid>/. Idempotent."""
    from huggingface_hub import hf_hub_download

    pdir = lcb_root() / "problems" / pid
    if (pdir / ".complete").exists():
        return "cached"
    if pdir.exists():
        shutil.rmtree(pdir)
    zdir = lcb_root() / "_zips"
    zpath = Path(hf_hub_download(TESTS_REPO, f"{pid}.zip", repo_type="dataset", revision=TESTS_REV, local_dir=zdir))
    tmp = pdir.with_name(pid + ".partial")
    if tmp.exists():
        shutil.rmtree(tmp)
    (tmp / "testdata").mkdir(parents=True)
    with zipfile.ZipFile(zpath) as zf:
        for info in zf.infolist():
            name = info.filename
            if info.is_dir():
                continue
            if not _MEMBER_RE.match(name):
                print(f"  {pid}: skipping unexpected zip member {name!r}", file=sys.stderr)
                continue
            with zf.open(info) as src, open(tmp / name, "wb") as dst:   # regular files only: no symlinks, no '..'
                shutil.copyfileobj(src, dst, 1 << 20)
    cfg = yaml.safe_load((tmp / "config.yaml").read_text())
    cases = parse_cases(cfg)
    missing = [c for c in cases if not (tmp / "testdata" / f"{c}.in").exists() or not (tmp / "testdata" / f"{c}.ans").exists()]
    if missing:
        raise RuntimeError(f"{pid}: missing test files for cases {missing[:10]}")
    if not (tmp / "checker.cpp").exists():
        raise RuntimeError(f"{pid}: no checker.cpp")
    extra = sorted({int(p.stem) for p in (tmp / "testdata").glob("*.in") if p.stem.isdigit()} - set(cases))
    meta = {"problem_id": pid, "cases": cases, "extra_cases_not_judged": extra, "zip_config": cfg}
    (tmp / "meta.json").write_text(json.dumps(meta))
    tmp.rename(pdir)
    (pdir / ".complete").touch()
    if not keep_zip:
        zpath.unlink(missing_ok=True)
    return "fetched"


def fetch_testlib() -> Path:
    inc = lcb_root() / "include"
    inc.mkdir(parents=True, exist_ok=True)
    dst = inc / "testlib.h"
    if not dst.exists():
        with urllib.request.urlopen(TESTLIB_URL, timeout=60) as r:
            tmp = dst.with_name(f"testlib.h.{os.getpid()}")
            tmp.write_bytes(r.read())
            tmp.replace(dst)
    return dst


def compile_checker(pid: str) -> Path:
    """Compile (once) and return the checker binary. Safe under concurrent callers (atomic rename)."""
    pdir = lcb_root() / "problems" / pid
    out = pdir / "checker"
    if out.exists():
        return out
    inc = fetch_testlib().parent
    tmp = pdir / f".checker.{os.getpid()}"
    r = subprocess.run(CHECKER_COMPILE + ["-I", str(inc), str(pdir / "checker.cpp"), "-o", str(tmp)],
                       capture_output=True, text=True, timeout=300)
    if r.returncode != 0:
        tmp.unlink(missing_ok=True)
        raise RuntimeError(f"{pid}: checker compilation failed:\n{r.stderr[-4000:]}")
    tmp.replace(out)
    return out


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", nargs="*", help="problem ids to download (default: all selected problems)")
    ap.add_argument("--index-only", action="store_true", help="only rebuild problems.jsonl and index.csv")
    ap.add_argument("--workers", type=int, default=8, help="parallel downloads")
    ap.add_argument("--keep-zips", action="store_true", help="keep the downloaded zips in data/lcbpro/_zips")
    args = ap.parse_args(argv)

    from huggingface_hub import HfApi

    print(f"data root: {lcb_root()}")
    rows = load_problem_rows()
    zip_ids = {f[:-4] for f in HfApi().list_repo_files(TESTS_REPO, repo_type="dataset", revision=TESTS_REV) if f.endswith(".zip")}
    problems = build_index(rows, zip_ids)
    n_inter = sum(is_interactive(r["problem_statement"]) for r in rows.values())
    n_nozip = sum(pid not in zip_ids for pid in rows)
    counts = {d: sum(p["difficulty"] == d for p in problems) for d in DIFFICULTIES}
    print(f"{len(rows)} unique problems; {n_inter} interactive, {n_nozip} without test zips -> kept {len(problems)} {counts}")
    write_index(problems)
    if args.index_only:
        return

    fetch_testlib()
    todo = [p["problem_id"] for p in problems]
    if args.only:
        unknown = set(args.only) - set(todo)
        if unknown:
            raise SystemExit(f"not in the selected pool: {sorted(unknown)}")
        todo = [p for p in todo if p in set(args.only)]
    failures = {}

    def job(pid: str) -> str:
        status = fetch_problem(pid, args.keep_zips)
        compile_checker(pid)
        return status

    with ThreadPoolExecutor(args.workers) as ex:
        futs = {ex.submit(job, pid): pid for pid in todo}
        for i, fut in enumerate(as_completed(futs), 1):
            pid = futs[fut]
            try:
                status = fut.result()
            except Exception as e:  # keep going; report at the end
                failures[pid] = str(e)
                status = "FAILED"
            print(f"[{i}/{len(todo)}] {pid}: {status}", flush=True)
    if failures:
        print(f"\n{len(failures)} problems failed:", file=sys.stderr)
        for pid, e in failures.items():
            print(f"  {pid}: {e}", file=sys.stderr)
        sys.exit(1)
    print("done")


if __name__ == "__main__":
    main()
