"""Sweep step-1 runs (shared presets) over problems x seeds, spread over several vLLM servers.

    python tools/sweep_step1.py                     # qwen3.8-27b-xhigh, easy/medium/hard 0-19, seeds 0-4, ports 8002 8003
    python tools/sweep_step1.py --difficulties easy --indices 0-4 --seeds 0-1 --ports 8002 --per-port 4 --dry-run

Each job is one `main.py --model <model> --task lcbpro --run steps1` process for a (difficulty, index, seed),
with model.port set to the server of the worker that runs it. Workers of all servers pull from one shared
queue, so a faster server simply takes more jobs.
  order     --order difficulty (default): difficulties in the order given (default easy -> medium -> hard),
            and within a difficulty seed by seed (all problems for seed 0 first, ...).
            --order seed: seed by seed, difficulties in the given order within each seed.
  skip      jobs whose experiment dir already has done.txt (checked here) or is locked by another process.
  retry     failed jobs (no done.txt: timeouts, server errors, ...) go back to the end of the queue,
            up to --retries times.
  health    before each job a worker checks its server (GET /v1/models); while the server is down the
            worker waits instead of burning through jobs.
  load      --max-load N: a job is admitted on a server only while the server's vLLM load (running + waiting
            requests from any client, read from /metrics) is below N, one admission per --settle seconds.
            This lets a new sweep share servers, e.g. take over slot by slot from a sweep that is draining.
Logs go to <runs_root>/_sweeps/<name>/ (runs/_sweeps/<name>/ by default): sweep.log, progress.txt (refreshed every minute), jobs.jsonl (one line
per finished attempt) and jobs/<difficulty>_<index>_s<seed>.log (the run's stdout/stderr).
Ctrl-C stops dispatching; running jobs get the interrupt too and are recorded as failed (no done.txt),
so restarting the same command resumes where it stopped.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import threading
import time
import urllib.request
from collections import Counter, deque
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from fbloop.config import resolve  # noqa: E402
from fbloop.paths import resolve_repo_path  # noqa: E402


def parse_range(text: str) -> list[int]:
    """'0-19' -> [0..19]; '0,3,5-7' -> [0,3,5,6,7]"""
    out: list[int] = []
    for part in text.split(","):
        a, _, b = part.partition("-")
        out += list(range(int(a), int(b) + 1)) if b else [int(a)]
    return out


LOAD_METRICS = ("vllm:num_requests_running", "vllm:num_requests_waiting")


def parse_load(metrics: str) -> int:
    """Sum of running + waiting requests in a vLLM Prometheus /metrics page (all engines / models)."""
    n = 0.0
    for line in metrics.splitlines():
        name = line.split("{", 1)[0].split(" ", 1)[0]
        if name in LOAD_METRICS:
            n += float(line.rsplit(" ", 1)[1])
    return int(n)


@dataclass
class Job:
    difficulty: str
    index: int
    seed: int
    exp_dir: Path
    attempts: int = 0
    history: list = field(default_factory=list)

    @property
    def name(self) -> str:
        return f"{self.difficulty}_{self.index}_s{self.seed}"

    def overrides(self) -> list[str]:
        return [f"task.difficulty={self.difficulty}", f"task.index={self.index}", f"run.seed={self.seed}"]


class Sweep:
    def __init__(self, args):
        self.a = args
        self.dir: Path | None = None       # <runs_root>/_sweeps/<name>, set once the configs are resolved
        self.log_f = None
        self.cond = threading.Condition()
        self.pending: deque[Job] = deque()
        self.in_flight: dict[str, tuple[Job, int, float]] = {}
        self.counts = Counter()
        self.per_port = Counter()
        self.durations: list[float] = []
        self.stop = False
        self.t0 = time.time()
        # --max-load: one admission at a time per server (the lock is held for --settle s after a launch)
        self.gates = {p: threading.Lock() for p in args.ports} if args.max_load is not None else {}

    def log(self, msg: str) -> None:
        line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}"
        print(line, flush=True)
        self.log_f.write(line + "\n")
        self.log_f.flush()

    # ------------------------------------------------------------------ jobs
    def build_jobs(self) -> list[Job]:
        if self.a.order == "difficulty":
            keys = [(d, s) for d in self.a.difficulties for s in self.a.seeds]
        else:
            keys = [(d, s) for s in self.a.seeds for d in self.a.difficulties]
        jobs = []
        for diff, seed in keys:
                for idx in self.a.indices:
                    c = resolve(self.a.model, self.a.task, self.a.run,
                                [f"task.difficulty={diff}", f"task.index={idx}", f"run.seed={seed}", *self.a.set])
                    if int(c.run["num_steps"]) != 1:
                        raise SystemExit(f"--run {self.a.run} has num_steps={c.run['num_steps']}; this sweeper is for step-1 runs")
                    jobs.append(Job(diff, idx, seed, c.exp_dir))
                    self.runs_root = resolve_repo_path(c.run["runs_root"])
        return jobs

    def command(self, job: Job, port: int) -> list[str]:
        return [sys.executable, str(ROOT / "main.py"), "--model", self.a.model, "--task", self.a.task,
                "--run", self.a.run, *job.overrides(), *self.a.set, f"model.port={port}"]

    # ------------------------------------------------------------------ servers
    def healthy(self, port: int) -> bool:
        try:
            with urllib.request.urlopen(f"http://{self.a.host}:{port}/v1/models", timeout=10) as r:
                return r.status == 200
        except Exception:
            return False

    def wait_healthy(self, port: int, worker: str) -> bool:
        warned = False
        while not self.stop:
            if self.healthy(port):
                if warned:
                    self.log(f"[{worker}] server on port {port} is back")
                return True
            if not warned:
                self.log(f"[{worker}] server on port {port} not responding; waiting")
                warned = True
            time.sleep(60)
        return False

    def server_load(self, port: int) -> int | None:
        """Running + waiting requests on the vLLM server (all clients), or None if /metrics is unreadable."""
        try:
            with urllib.request.urlopen(f"http://{self.a.host}:{port}/metrics", timeout=10) as r:
                return parse_load(r.read().decode())
        except Exception:
            return None

    def wait_capacity(self, port: int, worker: str) -> bool:
        warned = False
        while not self.stop:
            if not self.pending:                       # nothing left to admit; the caller re-checks the queue
                return True
            load = self.server_load(port)
            if load is not None and load < self.a.max_load:
                return True
            if load is None and not warned:
                self.log(f"[{worker}] cannot read load from port {port} /metrics; waiting")
                warned = True
            time.sleep(self.a.load_poll)
        return False

    # ------------------------------------------------------------------ workers
    def worker(self, port: int, slot: int) -> None:
        wname = f"{port}#{slot}"
        gate = self.gates.get(port)
        while True:
            with self.cond:
                while not self.pending and self.in_flight and not self.stop:
                    self.cond.wait()
                if self.stop or not self.pending:
                    return
            if gate:
                gate.acquire()
                if not self.wait_capacity(port, wname):
                    gate.release()
                    return
            with self.cond:
                if self.stop or not self.pending:      # emptied while waiting: re-check (retries may refill it)
                    if gate:
                        gate.release()
                    continue
                job = self.pending.popleft()
                job.attempts += 1
                self.in_flight[job.name] = (job, port, time.time())
            if gate:                                   # let the job's request reach /metrics before the next admission
                t = threading.Timer(self.a.settle, gate.release)
                t.daemon = True
                t.start()
            outcome = "error"
            try:
                if not self.wait_healthy(port, wname):
                    outcome = "stopped"
                    return
                outcome = self.run_job(job, port)
            finally:
                with self.cond:
                    self.in_flight.pop(job.name, None)
                    retry = outcome == "failed" and job.attempts <= self.a.retries and not self.stop
                    if retry:
                        self.pending.append(job)
                        self.counts["retried"] += 1
                    elif outcome == "stopped":
                        self.pending.appendleft(job)
                    else:
                        self.counts[outcome] += 1
                    self.cond.notify_all()

    def run_job(self, job: Job, port: int) -> str:
        t = time.time()
        with open(self.dir / "jobs" / f"{job.name}.log", "a") as f:
            f.write(f"\n===== attempt {job.attempts} on port {port} at {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.flush()
            rc = subprocess.run(self.command(job, port), stdout=f, stderr=subprocess.STDOUT, cwd=ROOT).returncode
        dt = time.time() - t
        reason = None
        summ = job.exp_dir / "summary.json"
        if summ.exists():
            try:
                reason = json.loads(summ.read_text()).get("finish_reason")
            except json.JSONDecodeError:
                pass
        if rc == 0 and (job.exp_dir / "done.txt").exists():
            outcome = reason or "done"
            self.durations.append(dt)
            self.per_port[port] += 1
        elif rc == 2:
            outcome = "locked"          # another process is running it
        else:
            outcome = "failed"
        rec = {"job": job.name, "attempt": job.attempts, "port": port, "rc": rc, "outcome": outcome,
               "finish_reason": reason, "seconds": round(dt, 1), "exp_dir": str(job.exp_dir)}
        with self.cond:
            with open(self.dir / "jobs.jsonl", "a") as jf:
                jf.write(json.dumps(rec) + "\n")
        self.log(f"[{port}] {job.name}: {outcome} ({reason}) in {dt / 60:.1f} min (attempt {job.attempts})")
        return "failed" if outcome == "failed" else ("locked" if outcome == "locked" else "done")

    # ------------------------------------------------------------------ progress
    def progress(self) -> str:
        with self.cond:
            done, failed, locked = self.counts["done"], self.counts["failed"] + self.counts["error"], self.counts["locked"]
            running, queued = len(self.in_flight), len(self.pending)
            runs = sorted(((j.name, p, time.time() - s) for j, p, s in self.in_flight.values()), key=lambda x: -x[2])
        el = time.time() - self.t0
        total = self.total
        finished = done + failed + locked
        rate = done / el * 3600 if el > 0 else 0
        left = total - finished
        eta = (left / (done / el)) if done else float("nan")
        lines = [f"{time.strftime('%Y-%m-%d %H:%M:%S')}  elapsed {el / 3600:.2f} h",
                 f"jobs {total}: done {done} (+{self.skipped} already done before), failed {failed}, "
                 f"locked/skipped {locked}, running {running}, queued {queued}, retried {self.counts['retried']}",
                 f"rate {rate:.1f} jobs/h; per port {dict(self.per_port)}",
                 f"ETA {eta / 3600:.1f} h (naive: remaining jobs / overall rate so far)" if done else "ETA: n/a yet",
                 "longest running: " + ", ".join(f"{n}@{p} {s / 60:.0f}m" for n, p, s in runs[:6])]
        if self.gates:
            lines.append(f"server load (max {self.a.max_load}): " + str({p: self.server_load(p) for p in self.a.ports}))
        return "\n".join(lines)

    def reporter(self) -> None:
        while not self.stop:
            (self.dir / "progress.txt").write_text(self.progress() + "\n")
            for _ in range(60):
                if self.stop:
                    return
                time.sleep(1)

    # ------------------------------------------------------------------ main
    def run(self) -> int:
        jobs = self.build_jobs()
        self.dir = self.runs_root / "_sweeps" / self.a.name
        (self.dir / "jobs").mkdir(parents=True, exist_ok=True)
        self.log_f = open(self.dir / "sweep.log", "a")
        todo = [j for j in jobs if not (j.exp_dir / "done.txt").exists()]
        self.skipped = len(jobs) - len(todo)
        self.total = len(todo)
        self.log(f"sweep {self.a.name}: {len(jobs)} jobs, {self.skipped} already done, {len(todo)} to run; "
                 f"ports {self.a.ports} x {self.a.per_port} workers; retries {self.a.retries}")
        self.log("command: " + " ".join(self.command(todo[0], self.a.ports[0])) if todo else "nothing to do")
        if self.a.dry_run or not todo:
            for j in todo[:10]:
                print("  ", j.name, j.exp_dir)
            return 0
        self.pending.extend(todo)
        threads = [threading.Thread(target=self.worker, args=(p, i), daemon=True)
                   for p in self.a.ports for i in range(self.a.per_port)]
        rep = threading.Thread(target=self.reporter, daemon=True)
        rep.start()
        for i, t in enumerate(threads):
            t.start()
            time.sleep(self.a.stagger)        # spread the start so prompt processing does not all hit at once
        try:
            while any(t.is_alive() for t in threads):
                time.sleep(2)
        except KeyboardInterrupt:
            self.log("interrupted: no new jobs; running jobs receive the interrupt too")
            with self.cond:
                self.stop = True
                self.cond.notify_all()
            for t in threads:
                t.join(timeout=120)
        self.stop = True
        (self.dir / "progress.txt").write_text(self.progress() + "\n")
        self.log("finished\n" + self.progress())
        return 0 if self.counts["failed"] == 0 else 1


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", default="qwen3.8-27b-xhigh")
    ap.add_argument("--task", default="lcbpro", help="task config (default: the generic one, no feedback type)")
    ap.add_argument("--run", default="steps1")
    ap.add_argument("--difficulties", nargs="+", default=["easy", "medium", "hard"], help="also the dispatch order")
    ap.add_argument("--indices", type=parse_range, default=parse_range("0-19"), help="e.g. 0-19 or 0,3,5-7")
    ap.add_argument("--seeds", type=parse_range, default=parse_range("0-4"))
    ap.add_argument("--order", choices=["difficulty", "seed"], default="difficulty",
                    help="difficulty: all seeds of each difficulty in turn; seed: all difficulties of each seed in turn")
    ap.add_argument("--ports", type=int, nargs="+", default=[8002, 8003])
    ap.add_argument("--host", default="localhost")
    ap.add_argument("--per-port", type=int, default=10, help="concurrent runs per server")
    ap.add_argument("--retries", type=int, default=1, help="extra attempts for failed jobs")
    ap.add_argument("--stagger", type=float, default=3.0, help="seconds between worker starts")
    ap.add_argument("--max-load", type=int, default=None,
                    help="admit a job on a server only while its vLLM load (running + waiting requests of all "
                         "clients, from /metrics) is below this; usually = --per-port (default: off)")
    ap.add_argument("--load-poll", type=float, default=15.0, help="seconds between /metrics polls (--max-load)")
    ap.add_argument("--settle", type=float, default=20.0,
                    help="seconds between admissions on one server, so a new request shows up in /metrics (--max-load)")
    ap.add_argument("--set", nargs="*", default=[], help="extra overrides for every job, e.g. task.tl_factor=1.0")
    ap.add_argument("--name", default=None, help="sweep name (log folder); default step1-<model>-<timestamp>")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    args.name = args.name or f"step1-{args.model}-{time.strftime('%Y%m%d-%H%M%S')}"
    sys.exit(Sweep(args).run())


if __name__ == "__main__":
    main()
