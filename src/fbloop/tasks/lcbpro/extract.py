"""Solution extraction, ported verbatim from the official LiveCodeBench Pro repo
(GavinZhengOI/LiveCodeBench-Pro, util.py: extract_longest_cpp_code).

1. Among fenced blocks opening with ```cpp at the start of a line, return the last one containing "#include".
2. Otherwise, from the last `int main(` backwards: brace-match main's body, extend upwards over the
   consecutive #include lines, and return that span if it contains "#include".
3. Otherwise None.
"""
from __future__ import annotations

import re


def extract_longest_cpp_code(text: str) -> str | None:
    fenced_blocks = re.findall(r"(?m)^```cpp\s*\n(.*?)\n```", text, flags=re.DOTALL)
    if fenced_blocks:
        for block in reversed(fenced_blocks):
            if "#include" in block:
                return block.strip()

    cleaned_text = text
    main_matches = list(re.finditer(r"int\s+main\s*\(", cleaned_text))
    if main_matches:
        for main in reversed(main_matches):
            main_start_pos = main.start()
            main_end_pos = main.end()
            brace_start = cleaned_text.find("{", main_end_pos)
            if brace_start == -1:
                continue
            brace_count = 0
            idx = brace_start
            text_len = len(cleaned_text)
            while idx < text_len:
                ch = cleaned_text[idx]
                if ch == "{":
                    brace_count += 1
                elif ch == "}":
                    brace_count -= 1
                    if brace_count == 0:
                        idx += 1
                        break
                idx += 1
            func_end = idx

            lines = cleaned_text.splitlines()
            line_start_indices = []
            curr_idx = 0
            for line in lines:
                line_start_indices.append(curr_idx)
                curr_idx += len(line) + 1

            main_line_index = None
            for i, start in enumerate(line_start_indices):
                if start <= main_start_pos < (start + len(lines[i]) + 1):
                    main_line_index = i
                    break
            if main_line_index is None:
                main_line_index = 0

            include_line_index = None
            for i in range(main_line_index, -1, -1):
                if re.match(r"^\s*#include", lines[i]):
                    include_line_index = i
                else:
                    if include_line_index is not None:
                        break

            candidate_start = (line_start_indices[include_line_index] if include_line_index is not None
                               else line_start_indices[main_line_index])
            candidate_code = cleaned_text[candidate_start:func_end].strip()
            if "#include" in candidate_code:
                return candidate_code
    return None
