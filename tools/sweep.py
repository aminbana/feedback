"""Sweep runs over (feedback type x) problems x seeds, spread over several vLLM servers.

    # 16-step fresh runs with compact feedback, step 1 loaded from the step-1 run of the same seed:
    python tools/sweep.py --feedbacks compact --run steps16_fresh_preset --seeds 0-4 --order seed \
        --preset 'runs/lcbpro/{difficulty}/{index}/none/base/{model_path}/1/none/{seed}'
    # step-1 (preset) runs, as tools/sweep_step1.py does with its own defaults:
    python tools/sweep.py --task lcbpro --run steps1 --seeds 0-15

Each job is one `main.py --model <model> --task <task> --run <run>` process for a (feedback, difficulty, index, seed),
with model.port set to the server of the worker that runs it. Workers of all servers pull from one shared
queue, so a faster server simply takes more jobs. A run is pinned to one server for all of its steps.
  tasks     --task <config>: one task config. --feedbacks a b ...: one task config per feedback type,
            --task-template (default lcbpro_{feedback}), all in one queue, type by type in the order given.
  preset    --preset <template>: run.preset of each job, filled with {difficulty} {index} {seed} {model}
            {model_path} {feedback}. Jobs whose preset has no done.txt are left out (logged), so the sweep
            covers exactly the (problem, seed) pairs whose step-1 run has finished. Jobs whose preset solved
            the problem stop at step 1 without an LLM call: they run first, --offline-workers at a time,
            outside the per-server slots and the --max-load gate.
  hints     ground_truth jobs of problems without a hint are left out (logged); a single main.py run fails instead.
  order     --order difficulty (default): difficulties in the order given (default easy -> medium -> hard),
            and within a difficulty seed by seed (all problems for seed 0 first, ...).
            --order seed: seed by seed, difficulties in the given order within each seed.
            Both apply within each feedback type.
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
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from fbloop.config import load_model, parse_overrides, resolve  # noqa: E402
from fbloop.paths import resolve_repo_path  # noqa: E402
from fbloop.tasks.base import MissingHint  # noqa: E402


def parse_range(text: str) -> list[int]:
    """'0-19' -> [0..19]; '0,3,5-7' -> [0,3,5,6,7]"""
    out: list[int] = []
    for part in text.split(","):
        a, _, b = part.partition("-")
        out += list(range(int(a), int(b) + 1)) if b else [int(a)]
    return out


def preset_solved(preset: str | None) -> bool:
    """True if the preset run's done.txt says it solved the problem (so a run loading it stops at step 1)."""
    if not preset:
        return False
    done = resolve_repo_path(preset) / "done.txt"
    return done.exists() and "solved: True" in done.read_text().splitlines()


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
    task: str
    feedback: str | None                # None: single --task (job names without a feedback prefix)
    difficulty: str
    index: int
    seed: int
    exp_dir: Path
    preset: str | None = None
    attempts: int = 0
    history: list = field(default_factory=list)

    @property
    def name(self) -> str:
        base = f"{self.difficulty}_{self.index}_s{self.seed}"
        return f"{self.feedback}_{base}" if self.feedback else base

    def overrides(self) -> list[str]:
        out = [f"task.difficulty={self.difficulty}", f"task.index={self.index}", f"run.seed={self.seed}"]
        return out + ([f"run.preset={self.preset}"] if self.preset else [])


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
    def tasks(self) -> list[tuple[str | None, str]]:
        """(feedback label or None, task config name), in dispatch order."""
        if self.a.feedbacks:
            return [(fb, self.a.task_template.format(feedback=fb)) for fb in self.a.feedbacks]
        return [(None, self.a.task)]

    def build_jobs(self) -> list[Job]:
        if self.a.order == "difficulty":
            keys = [(d, s) for d in self.a.difficulties for s in self.a.seeds]
        else:
            keys = [(d, s) for s in self.a.seeds for d in self.a.difficulties]
        jobs = []
        self.no_preset: list[str] = []
        self.no_hint: list[str] = []                   # difficulty/index of each left-out job
        model_path = load_model(self.a.model, parse_overrides(list(self.a.set))["model"])[0]["model_path"]
        for fb, task in self.tasks():
            for diff, seed in keys:
                for idx in self.a.indices:
                    preset = None
                    if self.a.preset:
                        preset = self.a.preset.format(difficulty=diff, index=idx, seed=seed, model=self.a.model,
                                                      model_path=model_path, feedback=fb)
                        if not (resolve_repo_path(preset) / "done.txt").exists():
                            self.no_preset.append(preset)
                            continue
                    ov = [f"task.difficulty={diff}", f"task.index={idx}", f"run.seed={seed}",
                          *([f"run.preset={preset}"] if preset else []), *self.a.set]
                    try:
                        c = resolve(self.a.model, task, self.a.run, ov)
                    except MissingHint:
                        self.no_hint.append(f"{diff}/{idx}")
                        continue
                    jobs.append(Job(task, fb, diff, idx, seed, c.exp_dir, preset))
                    self.runs_root = resolve_repo_path(c.run["runs_root"])
        if not jobs:
            raise SystemExit(f"no jobs ({len(self.no_preset)} left out because their preset has no done.txt, "
                             f"{len(self.no_hint)} because their problem has no ground-truth hint)")
        return jobs

    def command(self, job: Job, port: int) -> list[str]:
        return [sys.executable, str(ROOT / "main.py"), "--model", self.a.model, "--task", job.task,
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
        left = total - finished
        on_done, on_el = done - self.offline_done, time.time() - self.t_online   # rate/ETA: server jobs only
        rate = on_done / on_el * 3600 if on_el > 0 else 0
        eta = (left / (on_done / on_el)) if on_done else float("nan")
        lines = [f"{time.strftime('%Y-%m-%d %H:%M:%S')}  elapsed {el / 3600:.2f} h",
                 f"jobs {total}: done {done} (+{self.skipped} already done before), failed {failed}, "
                 f"locked/skipped {locked}, running {running}, queued {queued}, retried {self.counts['retried']}",
                 f"rate {rate:.1f} server jobs/h (+{self.offline_done} offline); per port {dict(self.per_port)}",
                 f"ETA {eta / 3600:.1f} h (naive: remaining jobs / server-job rate so far)" if on_done else "ETA: n/a yet",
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

    def run_offline(self, jobs: list[Job]) -> None:
        """Jobs whose preset already solved the problem end at step 1 without an LLM call: run them first,
        in parallel and outside the per-server slots and --max-load gate."""
        self.log(f"{len(jobs)} jobs have a solved preset (no LLM call): running them first, {self.a.offline_workers} at a time")
        port = self.a.ports[0]                          # never contacted; set in case the run does call the LLM

        def one(job: Job) -> None:
            with self.cond:
                job.attempts += 1
                self.in_flight[job.name] = (job, port, time.time())
            outcome = "failed"
            try:
                outcome = self.run_job(job, port)
            finally:
                with self.cond:
                    self.in_flight.pop(job.name, None)
                    self.counts[outcome] += 1

        with ThreadPoolExecutor(self.a.offline_workers) as ex:
            list(ex.map(one, jobs))

    # ------------------------------------------------------------------ main
    def run(self) -> int:
        jobs = self.build_jobs()
        self.offline_done, self.t_online = 0, time.time()
        self.dir = self.runs_root / "_sweeps" / self.a.name
        (self.dir / "jobs").mkdir(parents=True, exist_ok=True)
        self.log_f = open(self.dir / "sweep.log", "a")
        todo = [j for j in jobs if not (j.exp_dir / "done.txt").exists()]
        self.skipped = len(jobs) - len(todo)
        self.total = len(todo)
        self.log(f"sweep {self.a.name}: {len(jobs)} jobs, {self.skipped} already done, {len(todo)} to run; "
                 f"ports {self.a.ports} x {self.a.per_port} workers; retries {self.a.retries}")
        if self.no_preset:
            self.log(f"{len(self.no_preset)} jobs left out: preset has no done.txt, e.g. {self.no_preset[0]}")
        if self.no_hint:
            probs = list(dict.fromkeys(self.no_hint))
            self.log(f"{len(self.no_hint)} jobs left out: no ground-truth hint for {len(probs)} problems: {' '.join(probs)}")
        self.log("command: " + " ".join(self.command(todo[0], self.a.ports[0])) if todo else "nothing to do")
        if self.a.dry_run or not todo:
            for j in todo[:10]:
                print("  ", j.name, j.exp_dir)
            return 0
        offline = [j for j in todo if preset_solved(j.preset)]
        if offline:
            self.run_offline(offline)
            self.offline_done, self.t_online = self.counts["done"], time.time()
            todo = [j for j in todo if j not in offline]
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


def main(defaults: dict | None = None, name_prefix: str | None = None) -> None:
    """defaults: argparse defaults overriding the ones below (tools/sweep_step1.py keeps its old ones this way)."""
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", default="qwen3.8-27b-xhigh")
    tg = ap.add_mutually_exclusive_group()
    tg.add_argument("--task", default="lcbpro", help="one task config (default: the generic one, no feedback type)")
    tg.add_argument("--feedbacks", nargs="+", default=None,
                    help="feedback types, one task config each (--task-template), dispatched type by type")
    ap.add_argument("--task-template", default="lcbpro_{feedback}", help="task config name for --feedbacks")
    ap.add_argument("--run", default="steps1")
    ap.add_argument("--preset", default=None,
                    help="run.preset template, e.g. runs/lcbpro/{difficulty}/{index}/none/base/{model_path}/1/none/{seed}; "
                         "jobs whose preset has no done.txt are left out")
    ap.add_argument("--difficulties", nargs="+", default=["easy", "medium", "hard"], help="also the dispatch order")
    ap.add_argument("--indices", type=parse_range, default=parse_range("0-19"), help="e.g. 0-19 or 0,3,5-7")
    ap.add_argument("--seeds", type=parse_range, default=parse_range("0-4"))
    ap.add_argument("--order", choices=["difficulty", "seed"], default="difficulty",
                    help="difficulty: all seeds of each difficulty in turn; seed: all difficulties of each seed in turn")
    ap.add_argument("--ports", type=int, nargs="+", default=[8002, 8003, 8004])
    ap.add_argument("--host", default="localhost")
    ap.add_argument("--per-port", type=int, default=5, help="concurrent runs per server")
    ap.add_argument("--retries", type=int, default=0, help="extra attempts for failed jobs (a retry restarts the run)")
    ap.add_argument("--stagger", type=float, default=3.0, help="seconds between worker starts")
    ap.add_argument("--max-load", type=int, default=None,
                    help="admit a job on a server only while its vLLM load (running + waiting requests of all "
                         "clients, from /metrics) is below this; usually = --per-port (default: off)")
    ap.add_argument("--load-poll", type=float, default=15.0, help="seconds between /metrics polls (--max-load)")
    ap.add_argument("--settle", type=float, default=20.0,
                    help="seconds between admissions on one server, so a new request shows up in /metrics (--max-load)")
    ap.add_argument("--offline-workers", type=int, default=8,
                    help="parallel runs for jobs whose preset is already solved (no LLM call, no server slot)")
    ap.add_argument("--set", nargs="*", default=[], help="extra overrides for every job, e.g. task.tl_factor=1.0")
    ap.add_argument("--name", default=None,
                    help="sweep name (log folder); default <run>-<feedbacks or task>-<model>-<timestamp>")
    ap.add_argument("--dry-run", action="store_true")
    if defaults:
        ap.set_defaults(**defaults)
    args = ap.parse_args()
    if not args.name:
        what = "+".join(args.feedbacks) if args.feedbacks else args.task
        prefix = name_prefix or f"{args.run}-{what}"
        args.name = f"{prefix}-{args.model}-{time.strftime('%Y%m%d-%H%M%S')}"
    sys.exit(Sweep(args).run())


if __name__ == "__main__":
    main()
