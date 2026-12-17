"""Task interface. A task knows its problems, builds the round-1 prompt, extracts a solution from
an LLM answer, and evaluates it. Test-based tasks return an EvalResult that the execution-feedback
types (detailed / compact / aggregate) can render.

To add a task: subclass Task, register it in fbloop/tasks/__init__.py, add prompts/<name>/base/prompts.py
and a configs/task/<name>_*.yaml.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from collections import Counter
from dataclasses import asdict, dataclass, field
from pathlib import Path
from types import ModuleType

# verdict codes for single tests
OK, WA, TLE, MLE, RE, OLE, JE = "OK", "WA", "TLE", "MLE", "RE", "OLE", "JE"
# run-level status
JUDGED, COMPILE_ERROR, NO_CODE = "judged", "compile_error", "no_code"


@dataclass
class TestResult:
    __test__ = False   # not a pytest class
    id: int
    verdict: str
    time_ms: int
    memory_kb: int
    input: str                 # pointer: path of the input file, relative to the data root
    answer: str                # pointer: path of the expected-output file, relative to the data root
    input_bytes: int
    checker: str | None = None  # checker message (failed tests only)
    exit_code: int | None = None
    signal: int | None = None


@dataclass
class EvalResult:
    status: str                # JUDGED | COMPILE_ERROR | NO_CODE
    passed: int
    total: int
    tests: list[TestResult] = field(default_factory=list)
    compile_log: str = ""
    judge_s: float = 0.0
    notes: list[str] = field(default_factory=list)
    # outputs of (some) failed tests, kept in the run's temp dir for feedback; never serialized
    outputs: dict[int, Path] = field(default_factory=dict, repr=False)

    @property
    def all_passed(self) -> bool:
        return self.status == JUDGED and self.total > 0 and self.passed == self.total

    @property
    def verdicts(self) -> dict[str, int]:
        return dict(Counter(t.verdict for t in self.tests))

    def failed(self) -> list[TestResult]:
        return [t for t in self.tests if t.verdict != OK]

    def to_json(self) -> dict:
        d = asdict(self)
        d.pop("outputs")
        d.pop("compile_log")   # stored next to it as compile.log
        d["pass_rate"] = self.passed / self.total if self.total else 0.0
        d["all_passed"] = self.all_passed
        d["verdict_counts"] = self.verdicts
        return d

    @classmethod
    def from_json(cls, d: dict, compile_log: str = "") -> "EvalResult":
        tests = [TestResult(**t) for t in d.get("tests", [])]
        return cls(status=d["status"], passed=d["passed"], total=d["total"], tests=tests,
                   compile_log=compile_log, judge_s=d.get("judge_s", 0.0), notes=d.get("notes", []))


class MissingHint(FileNotFoundError):
    """The problem has no ground-truth hint: an error for a single run, a left-out problem for a sweep."""


class Task(ABC):
    name: str = ""
    DEFAULTS: dict = {}          # task-specific config keys (merged under the task YAML)
    DEFAULT_PATH: str = ""       # default task_path template
    SOLUTION_LANG: str = ""      # fence language used when showing code back to an LLM

    def __init__(self, cfg: dict, prompts: ModuleType, tmp_dir: Path):
        self.cfg, self.P, self.tmp_dir = cfg, prompts, tmp_dir

    @classmethod
    def path_fields(cls, cfg: dict) -> dict:
        """Fields available to the task_path template (besides the task config's own scalars)."""
        return {}

    @classmethod
    def ground_truth_hint(cls, cfg: dict) -> str:
        """Human-written hint for the configured problem (feedback type ground_truth); raises MissingHint if there is none."""
        raise NotImplementedError(f"task {cls.name!r} has no ground-truth hints")

    @abstractmethod
    def describe(self) -> dict:
        """Problem metadata recorded in summary.json."""

    @abstractmethod
    def initial_prompt(self) -> str:
        """Round-1 user message (shared by all feedback types and conversation styles)."""

    @abstractmethod
    def problem_text(self) -> str:
        """The problem as shown to an external reviewer."""

    @abstractmethod
    def extract(self, answer: str) -> str | None:
        """Solution code from an LLM answer, or None."""

    @abstractmethod
    def evaluate(self, code: str | None, work_dir: Path, keep_failed_outputs: int = 0) -> EvalResult:
        """Run the full evaluation. Keep the outputs of the `keep_failed_outputs` shortest failed tests."""

    @abstractmethod
    def read_test(self, test: TestResult) -> tuple[bytes, bytes]:
        """(input, expected output) of one test."""

    @abstractmethod
    def get_outputs(self, code: str, result: EvalResult, tests: list[TestResult]) -> dict[int, bytes]:
        """Program outputs for these tests: from result.outputs, else by re-running the code
        (needed when step 1 comes from a preset, whose outputs were not stored)."""
