# feedback

Sequential refinement loops with different kinds of feedback. An LLM gets a task, answers, the
environment evaluates the answer and returns feedback, and the LLM revises. This repeats until the
answer is correct or the step budget runs out. The first task is **LiveCodeBench Pro** (Codeforces
problems, C++, official test cases and testlib checkers).

## Setup

```bash
uv sync                                   # creates .venv (prompt "feedback") from uv.lock
source .venv/bin/activate
hf auth login                             # both LCB Pro datasets are gated: accept their terms first
python tools/prepare_lcbpro.py            # ~15 GB download, ~55 GB extracted into data/lcbpro
python tools/vllm_checker.py              # which model servers are up (+ launch commands for dead ones)
```

You need Linux ≥ 5.13 (Landlock), `gcc`/`g++` with static libstdc++, and uv. No root and no Docker.
Set `FBLOOP_DATA` to keep the data elsewhere and `FBLOOP_TMP` to change where per-run temp folders go.

## Running

```bash
python main.py --model qwen3.8-27b-medium --task lcbpro_detailed --run steps5_history
python main.py --model qwen3.8-27b-medium --task lcbpro_aggregate --run steps5_fresh \
    task.difficulty=medium task.index=17 run.seed=2 model.port=8003
```

`--model/--task/--run` take a name from `configs/<kind>/` or a path. Trailing `namespace.key=value`
arguments override YAML values (namespaces `model`, `task`, `run`, `evaluator`). Values are parsed
as YAML, and unknown task/run keys are rejected so typos fail loudly. `--print-config` and
`--print-prompt` show what would run without running it.

Exit codes: `0` finished or already done, `1` failed (no done.txt), `2` another process holds the lock.

Every run is an independent process with its own temp folder (auto-deleted) and a lock on its
experiment folder. Any number can run in parallel, e.g. ~6 per vLLM server with
`model.port=8002/8003/8004`. Each run judges with `judge_workers` (default 4) parallel test processes.

## Configs

| file | holds |
|---|---|
| `configs/model/*.yaml` | served model, host/port, `timeout_s` per LLM call (`none` = no limit, the default), chat-template kwargs (reasoning effort), sampling, vLLM serve args |
| `configs/task/lcbpro_<feedback>.yaml` | one per feedback type: difficulty, index, feedback type, `prompt_template`, `run_timeout_s` (`none` = no limit, the default), feedback parameters, judging parameters |
| `configs/task/lcbpro.yaml` | generic, no feedback type (`feedback: none`): only for single-step runs such as preset generation; rejected with `num_steps > 1` |
| `configs/run/*.yaml` | `seed` (repetition id only; seeds nothing), `num_steps` (max generations **including** the first), `conversation` (history / fresh; `none` for single-step runs only), `history_max_chars`, `preset` |

Results go to `runs/<task_path>/<model_path>/<run_path>`. Each `*_path` is a template filled from
its own config after overrides, so sweeping `task.index` never overwrites another run:

- `task_path` defaults to `lcbpro/{difficulty}/{index}/{feedback_tag}/{prompt_template}`. `feedback_tag` is the feedback type; for `llm_evaluator` it is `llm_evaluator-<evaluator model_path>`. `{problem_id}` is also available.
- `model_path` defaults to `{served_model_name}/{reasoning_effort}`. The included YAMLs set `qwen3.8-27b-medium` etc.
- `run_path` defaults to `{num_steps}/{conversation}/{seed}`.

If done.txt exists, the run exits at once. Otherwise the folder is wiped and the run starts fresh.
A folder that contains another experiment (from nested path templates) is never wiped.

## The loop

1. Step 1 sends the benchmark's original prompt. Both conversation styles and all feedback types use it.
2. The answer is parsed with the official LCB Pro extractor (last ```` ```cpp ```` block containing `#include`).
3. The code is compiled and run on **all** official tests in the sandbox, and every verdict is recorded.
4. If all tests pass, the run stops (`solved`). If the step budget is used up, it stops (`budget_exhausted`). Both write done.txt.
5. Otherwise feedback is built and the next step starts.

**No extractable code.** This covers an empty answer, a missing fence, or a truncated reply; a compile error does not count, since the code exists. Such a step is recorded (`no_code`, 0 passed) and consumes a step. It gets no feedback and never enters the conversation. The next step re-sends exactly the same prompt:

- If an earlier step produced code, the prompt is conditioned on the latest such step, including its stored feedback (a review is reused, not re-requested).
- Otherwise it is the round-1 prompt. This also applies when a preset's step 1 has no code.

With `num_steps: 1`, the step is simply recorded and done.txt is written. `summary.json` records each step's `prompt_from_step` (0 = the round-1 prompt). done.txt's `final_passed` is the result of the latest step that produced code (0/N if none did), alongside `last_step_status`.

A run **fails without done.txt** in these cases:

- an LLM call exceeds `timeout_s` (only when set; `none` disables the check)
- the run exceeds `run_timeout_s` (only when set; `none` disables the check)
- the server is unreachable or returns an error, including a prompt longer than the context window
- SIGTERM or Ctrl-C

In each case `summary.json` gets `status: failed` with a `finish_reason`, and `error.txt` holds the traceback.

**Feedback types.** Code is always fully executed; the types differ only in what the agent sees:

| type | the agent sees |
|---|---|
| `detailed` | input / output / expected output (+ checker message) of the `k` failing tests with the shortest inputs, raw and unfiltered |
| `compact` | the same tests with long lines as `h1 .. h5 ... t1 .. t5 [n items]`, long blocks as first/last lines, long tokens as `abc...xyz [n chars]`, plus token mismatch count and first mismatch |
| `aggregate` | `passed/total` plus verdict counts (e.g. `wrong answer: 30, time limit exceeded: 7`) |
| `llm_evaluator` | prescriptive review by a fresh-context LLM that sees the problem and the code only. The reviewer model is `evaluator_model`, defaulting to the agent's model; override it with `evaluator.*` |
| `self_reflection` | only a request to check and revise |
| `ground_truth` | that its code is incorrect, plus the problem's human-written editorial (the same text every step, no execution results) |

On a compile error, detailed and compact show the compiler output and aggregate says it failed to compile.

**Ground truth.** `ground_truth` reads `data/lcbpro/ground_truth/<problem_id>/`, filled by `python tools/fetch_ground_truth.py`
(first 20 problems per difficulty by default; `--difficulties`, `--indices`):

- `hint.md`: the official Codeforces editorial from `open-r1/codeforces`, verbatim except `$$$` → `$` and that "Hint N" sections are dropped when a solution section follows them (kept if that solution says to read the hints). If an editorial builds on the easy version's, that one is put in front. Missing editorials can be added from saved Codeforces pages (put the HTML in `data/lcbpro/editorial_pages/` and run `python tools/import_editorial_page.py`) or by hand; reruns never overwrite existing files without `--force`. Exception: 1990A–D (easy 7–10) only have a video editorial, so their text was written by Claude, not a human; `hint.kind` in `meta.json` says so. A program written from each text passes all local tests.
- `solution.cpp`: an accepted contestant submission that passes all local tests. Reference only, never shown to the agent.
- `meta.json`: sources, and known gaps in the editorial.

A problem without `hint.md` is a hard error for a single run, raised before any LLM call. `tools/sweep.py` leaves such problems out, logs which ones, and runs the rest.

**Conversation styles.**

- `history` resends the whole conversation, with final answers only (no reasoning traces) and each round's feedback as a user message. Beyond `history_max_chars`, it keeps round 1 plus its feedback and as many of the latest rounds as fit; the latest round is always kept.
- `fresh` sends one self-contained prompt each step: problem + previous code + its feedback.

**Presets.** These share step 1 across feedback types:

1. Make one generation with the generic task: `--task lcbpro --run steps1`. It lands in `runs/lcbpro/<difficulty>/<index>/none/base/<model>/1/none/<seed>`; feedback type and conversation style are both `none`.
2. Run the feedback types with `--run steps5_history_preset run.preset=<that experiment folder>`.

Step 1's code and evaluation are copied, not re-generated. Program outputs are not stored, so the
k shortest failing tests are re-run when detailed/compact feedback needs them. The preset path is
literal and is not checked against the current config, but it must contain done.txt (a finished run).
If its step 1 has no code, step 2 retries the round-1 prompt.

## Outputs (per experiment folder)

```
config.yaml            resolved configs, CLI overrides, host, pid
summary.json           status, finish_reason, problem, per-step pass counts/verdicts/latency (updated every step)
run.log
step_NN/generation.txt every input message the model saw, its reasoning trace, its output
step_NN/generation.json  same + usage, finish_reason, latency, request parameters
step_NN/code.cpp       extracted solution
step_NN/eval.json      per-test verdict, time, memory, checker message, pointers to the test files
step_NN/compile.log
step_NN/feedback.txt   exactly what was inserted into later prompts (+ feedback.json); steps with code only
step_NN/evaluator.txt  the reviewer's full generation (llm_evaluator)
done.txt | error.txt
```

## Prompts

Every string any LLM sees is in `prompts/<task>/<template>/prompts.py`, e.g. [prompts/lcbpro/base/prompts.py](prompts/lcbpro/base/prompts.py).
That covers the round-1 prompt, history/fresh wrappers, the per-feedback-type revise instructions,
report formats and the reviewer prompt. To add a template, copy `prompts/<task>/base/` to
`prompts/<task>/<name>/`, redefine every variant, and set `prompt_template: <name>`. A new task gets
its own `prompts/<task>/` folder. Step 1 is the official LCB Pro instruction plus the statement.
The real Codeforces time and memory limits are appended, because the statements omit them despite
what the instruction says.

## LiveCodeBench Pro specifics

- **Pool.** The union of all splits gives 864 problems. Dropping 41 interactive problems and 158 without test zips (including all of `quater_2025_7_9`) leaves 682: easy 383, medium 237, hard 62. Within a difficulty, problems are numbered from 0 in (contest, letter) order. The mapping is committed as [data/lcbpro/index.csv](data/lcbpro/index.csv) and depends only on the pinned dataset revisions in `prepare.py`.
- **Judging.** Mirrors the official judge (LightCPVerifier): `g++ -O2 -pipe -static -s -std=gnu++17`, CPU = TL, wall = 2×TL, address space = stack = ML, testlib checker (exit 0 = accepted).
  - The limits are the real Codeforces ones from the parquet, not the 2 s / 512 MB placeholder in the zips. `tl_factor` scales TL for judging only.
  - Tests are 1..n_cases as in the official config, but all of them run; the official judge stops at the first failure.
- **Bad tests.** Some official tests have a wrong expected output, so correct code cannot pass them. Known cases are listed in [bad_tests.yaml](src/fbloop/tasks/lcbpro/bad_tests.yaml) (26 tests in medium 3, 4 and hard 5, 9, 10; only problems 0-19 of each difficulty were checked) and left out of judging and feedback. `task.skip_bad_tests=false` restores the official set. `python tools/rescore.py` applies the list to older single-step runs.
- **Verdicts.** Peak RSS above ML, `bad_alloc`, or static data larger than ML give MLE. SIGXFSZ gives OLE.
- **Sandbox** (`src/fbloop/sandbox/fbsandbox.c`, compiled on first use). It applies rlimits, then Landlock (only the solution binary is readable/executable; no other filesystem access, no TCP), then seccomp:
  - no fork, sockets, ptrace or io_uring
  - signals, prlimit and scheduling calls may only target the process itself
  - threads are allowed

  Backends are pluggable via `sandbox:` in the task YAML.

## Extending

- **New task:** subclass `fbloop.tasks.base.Task`, register it in `fbloop/tasks/__init__.py`, and add `prompts/<task>/base/prompts.py` and `configs/task/<task>_*.yaml`.
- **New feedback type:** subclass `Feedback` in `fbloop/feedback.py`, add it to `FEEDBACKS`, and add its prompt variants.

## Tests

`pytest` runs in about 1 minute. It uses a fake vLLM server and needs problem 1983A (`python tools/prepare_lcbpro.py --only 1983A`).
