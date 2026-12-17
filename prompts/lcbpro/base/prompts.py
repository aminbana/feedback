"""Prompt template "base" for LiveCodeBench Pro.

Every string any LLM sees in an lcbpro run (the agent and the external reviewer) is defined here.
{placeholders} are filled by the harness. New template: copy this folder to prompts/lcbpro/<name>/, edit
every variant, and set `prompt_template: <name>` in the task YAML.
"""

SYSTEM = None   # no system message (the official benchmark uses none)

# ── Round 1: shared by all feedback types and both conversation styles ──────────────────────────
# Official LiveCodeBench Pro instruction (GavinZhengOI/LiveCodeBench-Pro, api_interface.py), verbatim.
INSTRUCTION = (
    "You are a competitive programmer. You will be given a problem statement, please implement solution in C++. "
    "The execution time and memory limit are also stated in the statement so be aware of the complexity of the "
    "program. Please wrap the code in ```cpp and ``` so that it is properly formatted."
)
# The dataset statements omit the limits (despite the instruction above), so they are appended.
PROBLEM = "{statement}\n\nTime limit: {time_limit} s\nMemory limit: {memory_limit} MB"
INITIAL = "{instruction}\n\n{problem}"

# ── Rounds 2+: how the feedback is delivered ─────────────────────────────────────────────────────
# history: one new user message after the agent's previous answer (earlier rounds stay in context).
HISTORY = "{feedback}\n\n{revise}"
# fresh: a single self-contained user message; {code} is the previous attempt's extracted code.
FRESH = "{initial}\n\nYour previous code:\n```cpp\n{code}\n```\n\n{feedback}\n\n{revise}"
# history mode, when middle rounds are dropped to fit `history_max_chars` (appended to round 1's feedback).
# (A reply without an extractable code block gets no prompt of its own: the next step re-sends the same prompt.)
HISTORY_OMITTED = "[rounds {first}-{last} omitted]"

_FORMAT = "Reply with the complete program in a single ```cpp block."
REVISE = {
    "detailed": "Fix your code. " + _FORMAT,
    "compact": "Fix your code. " + _FORMAT,
    "aggregate": "Fix your code. " + _FORMAT,
    "llm_evaluator": "Revise your code accordingly. " + _FORMAT,
    "self_reflection": "Revise your code if needed. " + _FORMAT,
    "ground_truth": "Fix your code. " + _FORMAT,
}

# ── Feedback bodies ──────────────────────────────────────────────────────────────────────────────
VERDICTS = {"WA": "wrong answer", "TLE": "time limit exceeded", "MLE": "memory limit exceeded",
            "RE": "runtime error", "OLE": "output limit exceeded", "JE": "judge error"}

# 1. detailed: raw input / output / expected output of the k shortest failing tests
DETAILED = "Your code passed {passed}/{total} tests. Shortest failing tests:\n\n{tests}"
DETAILED_TEST = "Test {id}: {verdict}\n{checker}Input:\n{input}\nOutput:\n{output}\nExpected output:\n{expected}"
DETAILED_COMPILE_ERROR = "Your code failed to compile:\n{log}"

# 2. compact: same tests, long data abbreviated, plus token mismatch statistics
COMPACT = ("Your code passed {passed}/{total} tests. Shortest failing tests "
           "(long data shown as `head ... tail [size]`):\n\n{tests}")
COMPACT_TEST = ("Test {id}: {verdict}\n{checker}Input ({input_lines}):\n{input}\nOutput ({output_lines}):\n{output}\n"
                "Expected output ({expected_lines}):\n{expected}\n{mismatch}")
COMPACT_COMPILE_ERROR = "Your code failed to compile ({n} lines of compiler output, first ones shown):\n{log}"
MISMATCH = "Mismatched tokens: {count} of {total}; first at line {line}, token {token}: got {got}, expected {expected}"
MISMATCH_NONE = "Mismatched tokens: 0 (the checker rejected the output anyway)"
END_OF_OUTPUT = "<end>"
ITEMS = "[{n} items]"          # a line with many tokens
CHARS = "[{n} chars]"          # a very long token (e.g. a string)
LINES_OMITTED = "..."          # between the first and last lines of a long block
LINE_ONE = "1 line"
LINES = "{n} lines"
EMPTY = "(empty)"
CHECKER = "Checker: {message}\n"   # testlib checker message, used by detailed and compact

# 3. aggregate: numbers only
AGGREGATE = "Your code passed {passed}/{total} tests ({verdicts})."
AGGREGATE_COMPILE_ERROR = "Your code failed to compile, so it passed 0/{total} tests."
AGGREGATE_VERDICT = "{name}: {count}"      # joined with ", "

# 4. llm_evaluator: what the agent sees, and the reviewer's own prompt (fresh context, problem + code only)
REVIEW = "A reviewer checked your code:\n\n{review}"
EVALUATOR_SYSTEM = None
EVALUATOR = (
    "Review this C++ solution to a competitive programming problem. Point out its mistakes (wrong logic, "
    "missed edge cases, too slow or too much memory for the limits) and say concretely how to fix each one. "
    "Do not write the corrected code.\n\nProblem:\n{problem}\n\nSolution:\n```cpp\n{code}\n```"
)

# 5. self_reflection: no external information
SELF_REFLECTION = "Check your code carefully for mistakes."

# 6. ground_truth: the human-written editorial, the same at every step
GROUND_TRUTH = "Your code is incorrect. Here is the editorial for this problem:\n\n{hint}"
