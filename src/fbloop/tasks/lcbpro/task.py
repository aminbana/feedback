"""LiveCodeBench Pro: C++ solutions judged on the official test cases with testlib checkers.

Judging mirrors the official judge (YanagiOrigami/LightCPVerifier) except where noted:
  compile  g++ -O2 -pipe -static -s -std=gnu++17
  limits   CPU = TL, wall = 2*TL, address space = stack = ML (real Codeforces TL/ML from the parquet,
           not the 2s/512m placeholder in the zips), times `tl_factor`
  tests    1..n_cases from the zip config, ALL of them (the official judge stops at the first failure),
           minus the few with a wrong expected output (bad_tests.yaml; skip_bad_tests: false keeps them)
  checker  testlib checker: checker <input> <output> <answer>; exit 0 = accepted
"""
from __future__ import annotations

import json
import shutil
import signal
import struct
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path

from fbloop.paths import data_root
from fbloop.sandbox import make_sandbox
from fbloop.tasks.base import (COMPILE_ERROR, JE, JUDGED, MLE, NO_CODE, OK, OLE, RE, TLE, WA, EvalResult, Task,
                               TestResult)
from fbloop.tasks.lcbpro.bad_tests import good_cases
from fbloop.tasks.lcbpro.extract import extract_longest_cpp_code
from fbloop.tasks.lcbpro.ground_truth import read_hint
from fbloop.tasks.lcbpro.prepare import compile_checker, lcb_root

COMPILE = ["g++", "-O2", "-pipe", "-static", "-s", "-std=gnu++17"]


class JudgeError(RuntimeError):
    pass


@lru_cache(maxsize=1)
def load_problems() -> dict[tuple[str, int], dict]:
    path = lcb_root() / "problems.jsonl"
    if not path.exists():
        raise FileNotFoundError(f"{path} not found: run `python tools/prepare_lcbpro.py` first")
    out = {}
    with open(path) as f:
        for line in f:
            p = json.loads(line)
            out[(p["difficulty"], int(p["index"]))] = p
    return out


def get_problem(difficulty: str, index: int) -> dict:
    probs = load_problems()
    key = (difficulty, int(index))
    if key not in probs:
        n = sum(d == difficulty for d, _ in probs)
        raise KeyError(f"no lcbpro problem {difficulty}/{index} (that difficulty has indices 0..{n - 1})")
    return probs[key]


def fmt_seconds(ms: int) -> str:
    s = f"{ms / 1000:.3f}".rstrip("0").rstrip(".")
    return s


def elf_load_size(path: Path) -> int:
    """Total memory size of the PT_LOAD segments (code + data + bss) of a 64-bit ELF."""
    with open(path, "rb") as f:
        hdr = f.read(64)
        if hdr[:4] != b"\x7fELF" or hdr[4] != 2:
            return 0
        e_phoff, = struct.unpack_from("<Q", hdr, 32)
        e_phentsize, e_phnum = struct.unpack_from("<HH", hdr, 54)
        f.seek(e_phoff)
        ph = f.read(e_phentsize * e_phnum)
    total = 0
    for i in range(e_phnum):
        p_type, = struct.unpack_from("<I", ph, i * e_phentsize)
        if p_type == 1:  # PT_LOAD
            p_memsz, = struct.unpack_from("<Q", ph, i * e_phentsize + 40)
            total += p_memsz
    return total


class LCBProTask(Task):
    name = "lcbpro"
    SOLUTION_LANG = "cpp"
    DEFAULTS = {
        "difficulty": "easy",      # easy | medium | hard
        "index": 0,                # 0-based, within the difficulty (see data/lcbpro/index.csv)
        "tl_factor": 1.0,          # multiplies the Codeforces time limit (judging only; the prompt shows the original)
        "judge_workers": 4,        # tests run in parallel within one run
        "sandbox": "noroot",
        "skip_bad_tests": True,    # leave out the official tests with a wrong expected output (bad_tests.yaml)
    }
    DEFAULT_PATH = "lcbpro/{difficulty}/{index}/{feedback_tag}/{prompt_template}"

    def __init__(self, cfg, prompts, tmp_dir):
        super().__init__(cfg, prompts, tmp_dir)
        self.problem = get_problem(cfg["difficulty"], cfg["index"])
        self.pid = self.problem["problem_id"]
        self.pdir = lcb_root() / "problems" / self.pid
        if not (self.pdir / ".complete").exists():
            raise FileNotFoundError(f"test cases of {self.pid} missing: python tools/prepare_lcbpro.py --only {self.pid}")
        meta = json.loads((self.pdir / "meta.json").read_text())
        self.cases: list[int] = good_cases(self.pid, meta["cases"]) if cfg["skip_bad_tests"] else meta["cases"]
        self.tl_ms = int(self.problem["time_limit_ms"])
        self.ml_mb = int(self.problem["memory_limit_mb"])
        self.sandbox = make_sandbox(cfg["sandbox"])
        self.checker = compile_checker(self.pid)
        root = data_root()
        self.case_files = {c: (self.pdir / "testdata" / f"{c}.in", self.pdir / "testdata" / f"{c}.ans") for c in self.cases}
        self.case_ptrs = {c: (str(i.relative_to(root)), str(a.relative_to(root))) for c, (i, a) in self.case_files.items()}
        self.case_size = {c: i.stat().st_size for c, (i, _) in self.case_files.items()}

    @classmethod
    def path_fields(cls, cfg):
        return {"problem_id": get_problem(cfg["difficulty"], cfg["index"])["problem_id"]}

    @classmethod
    def ground_truth_hint(cls, cfg):
        return read_hint(get_problem(cfg["difficulty"], cfg["index"]))

    def describe(self):
        p = self.problem
        return {"problem_id": self.pid, "title": p["title"], "link": p["link"], "difficulty": p["difficulty"],
                "index": p["index"], "time_limit_ms": self.tl_ms, "memory_limit_mb": self.ml_mb,
                "n_tests": len(self.cases), "splits": p["splits"]}

    # ---------------------------------------------------------------- prompts
    def problem_text(self) -> str:
        return self.P.PROBLEM.format(statement=self.problem["statement"], time_limit=fmt_seconds(self.tl_ms),
                                     memory_limit=self.ml_mb)

    def initial_prompt(self) -> str:
        return self.P.INITIAL.format(instruction=self.P.INSTRUCTION, problem=self.problem_text())

    def extract(self, answer: str) -> str | None:
        return extract_longest_cpp_code(answer or "")

    # ---------------------------------------------------------------- judging
    def compile(self, code: str, wd: Path) -> tuple[bool, str, Path]:
        wd.mkdir(parents=True, exist_ok=True)
        (wd / "sol.cpp").write_text(code)
        log = wd / "compile.log"
        gxx = shutil.which(COMPILE[0])
        if gxx is None:
            raise JudgeError(f"{COMPILE[0]} not found on PATH")
        st = self.sandbox.run([gxx] + COMPILE[1:] + ["-o", "sol", "sol.cpp"], stdout=log, stderr=log, cwd=wd,
                              cpu_ms=60_000, wall_ms=120_000, as_mb=8192, fsize_mb=1024, restrict=False)
        if st.setup_error:
            raise JudgeError(f"sandbox setup failed while compiling: {st.setup_error} (errno {st.errno})")
        text = log.read_text(errors="replace")
        ok = st.exit_code == 0 and (wd / "sol").exists()
        if st.wall_timeout or (st.exit_code is None and not ok):
            text += "\n[compilation timed out or was killed]"
        return ok, text, wd / "sol"

    def evaluate(self, code, work_dir, keep_failed_outputs=0) -> EvalResult:
        t0 = time.time()
        total = len(self.cases)
        if code is None:
            return EvalResult(status=NO_CODE, passed=0, total=total)
        ok, log, binary = self.compile(code, work_dir)
        if not ok:
            return EvalResult(status=COMPILE_ERROR, passed=0, total=total, compile_log=log, judge_s=time.time() - t0)

        order = sorted(self.cases, key=lambda c: (self.case_size[c], c))     # shortest first
        notes = []
        static_bytes = elf_load_size(binary)
        if static_bytes > self.ml_mb << 20:   # e.g. a huge global array: the address-space limit kills it at exec
            notes.append(f"static memory {static_bytes >> 20} MB exceeds the limit")
            tests = [self._result(c, MLE) for c in order]
            return EvalResult(status=JUDGED, passed=0, total=total, tests=tests, compile_log=log,
                              judge_s=time.time() - t0, notes=notes)

        out_dir = work_dir / "out"
        out_dir.mkdir(exist_ok=True)
        keeper = _OutputKeeper(keep_failed_outputs)
        ex = ThreadPoolExecutor(max(1, int(self.cfg["judge_workers"])))
        try:
            results = list(ex.map(lambda c: self._run_case(c, binary, out_dir, keeper), order))
        finally:   # on a run timeout / interrupt, drop the queued tests instead of running them all
            ex.shutdown(wait=True, cancel_futures=True)
        passed = sum(r.verdict == OK for r in results)
        if any(r.verdict == JE for r in results):
            notes.append("judge error on some tests (checker failure)")
        return EvalResult(status=JUDGED, passed=passed, total=total, tests=sorted(results, key=lambda r: r.id),
                          compile_log=log, judge_s=time.time() - t0, notes=notes, outputs=keeper.kept())

    def _result(self, case: int, verdict: str, **kw) -> TestResult:
        inp, ans = self.case_ptrs[case]
        return TestResult(id=case, verdict=verdict, time_ms=kw.pop("time_ms", 0), memory_kb=kw.pop("memory_kb", 0),
                          input=inp, answer=ans, input_bytes=self.case_size[case], **kw)

    def _limits(self, ans: Path) -> dict:
        cpu = int(round(self.tl_ms * float(self.cfg["tl_factor"])))
        fsize = max(64, 2 * (ans.stat().st_size >> 20) + 1)
        return dict(cpu_ms=cpu, wall_ms=2 * cpu, as_mb=self.ml_mb, stack_mb=self.ml_mb, fsize_mb=fsize)

    def _execute(self, case: int, binary: Path, out: Path):
        inp, ans = self.case_files[case]
        err = out.with_suffix(".err")
        lim = self._limits(ans)
        st = self.sandbox.run([binary], stdin=inp, stdout=out, stderr=err, restrict=True, **lim)
        stderr_head = err.read_bytes()[:4096].decode(errors="replace") if err.exists() else ""
        err.unlink(missing_ok=True)
        if st.setup_error:
            if st.setup_error == "exec" and st.errno == 12:   # ENOMEM
                return MLE, st
            raise JudgeError(f"sandbox setup failed at {st.setup_error} (errno {st.errno})")
        if st.wall_timeout or st.cpu_ms > lim["cpu_ms"] or st.signal == signal.SIGXCPU:
            return TLE, st
        if st.maxrss_kb > self.ml_mb * 1024:
            return MLE, st
        if st.signal == signal.SIGXFSZ:
            return OLE, st
        if st.signal is not None or st.exit_code != 0:
            return (MLE if "bad_alloc" in stderr_head else RE), st
        return OK, st

    def _check(self, case: int, out: Path) -> tuple[str, str]:
        inp, ans = self.case_files[case]
        cout, cerr = out.with_suffix(".chk"), out.with_suffix(".chkerr")
        st = self.sandbox.run([self.checker, inp, out, ans], stdout=cout, stderr=cerr, cpu_ms=10_000,
                              wall_ms=20_000, as_mb=4096, fsize_mb=64, restrict=False)
        msg = (cerr.read_bytes()[:2000] + cout.read_bytes()[:2000]).decode(errors="replace").strip()
        cout.unlink(missing_ok=True)
        cerr.unlink(missing_ok=True)
        if st.exit_code == 0:
            return OK, msg
        if st.exit_code in (1, 2, 7):     # testlib: WA, PE, points
            return WA, msg
        return JE, msg or f"checker exit={st.exit_code} signal={st.signal}"

    def _run_case(self, case: int, binary: Path, out_dir: Path, keeper: "_OutputKeeper") -> TestResult:
        out = out_dir / f"{case}.out"
        verdict, st = self._execute(case, binary, out)
        msg = None
        if verdict == OK:
            verdict, msg = self._check(case, out)
            if verdict == OK:
                msg = None
        res = self._result(case, verdict, time_ms=st.cpu_ms, memory_kb=st.maxrss_kb, checker=msg,
                           exit_code=st.exit_code, signal=st.signal)
        keeper.offer(res, out)
        return res

    # ---------------------------------------------------------------- feedback support
    def read_test(self, test: TestResult) -> tuple[bytes, bytes]:
        inp, ans = self.case_files[test.id]
        return inp.read_bytes(), ans.read_bytes()

    def get_outputs(self, code, result, tests):
        out = {}
        missing = [t for t in tests if t.id not in result.outputs or not result.outputs[t.id].exists()]
        for t in tests:
            if t not in missing:
                out[t.id] = result.outputs[t.id].read_bytes()
        if missing:
            wd = self.tmp_dir / f"rerun_{time.time_ns()}"
            ok, log, binary = self.compile(code, wd)
            if not ok:
                raise JudgeError("re-running preset code: compilation failed")
            for t in missing:
                p = wd / f"{t.id}.out"
                self._execute(t.id, binary, p)
                out[t.id] = p.read_bytes() if p.exists() else b""
            shutil.rmtree(wd, ignore_errors=True)
        return out


class _OutputKeeper:
    """Keeps the stdout files of the k shortest (by input size) failed tests; deletes the rest at once,
    so a step never holds more than workers + k outputs on disk."""

    def __init__(self, k: int):
        self.k, self.lock, self.items = k, threading.Lock(), []   # items: (input_bytes, id, path)

    def offer(self, res: TestResult, path: Path) -> None:
        if res.verdict == OK or self.k <= 0:
            path.unlink(missing_ok=True)
            return
        with self.lock:
            self.items.append((res.input_bytes, res.id, path))
            self.items.sort()
            while len(self.items) > self.k:
                self.items.pop()[2].unlink(missing_ok=True)

    def kept(self) -> dict[int, Path]:
        return {i: p for _, i, p in self.items}
