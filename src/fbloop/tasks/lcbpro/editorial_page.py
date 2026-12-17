"""Import official editorials from Codeforces pages saved in a browser ("Webpage, Complete" or HTML only).

    python tools/import_editorial_page.py                  # every page in data/lcbpro/editorial_pages/
    python tools/import_editorial_page.py page.html --dry-run

Writes data/lcbpro/ground_truth/<problem_id>/hint.md (+ the source in meta.json) for the LCB Pro problems on the page
(--indices within each difficulty, 0-19 by default).
The text is verbatim: math from its LaTeX source as $...$, spoiler titles as heading lines, list items as "• ".
Headings like "E1, E2" share one text. Left out: code (sections titled so, or with nothing but a code block), problem polls, text outside the sections of a problem that has a
solution section (credits, remarks; reported unless it is only credits), placeholders ("TBA"), and "Hint" sections when the problem also has a solution section, unless that solution says to read the
hints (it is not understandable without them). Very short solutions are reported, to be judged by hand. Anything that cannot be represented
(images, code blocks in the middle of text) is reported. Existing hints are kept unless --force is given.
"""
from __future__ import annotations

import argparse
import json
import re
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path

from fbloop.tasks.lcbpro.ground_truth import BUILDS_ON, build_hint, ground_truth_dir, parse_indices
from fbloop.tasks.lcbpro.prepare import lcb_root

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
BLOCK = {"p", "div", "ul", "ol", "li", "center", "h1", "h2", "h3", "h4", "h5", "h6", "table", "tr", "blockquote", "pre"}
PROBLEM_URL = re.compile(r"/(?:contest/(\d+)/problem|problemset/problem/(\d+))/(\w+)")
HINT = re.compile(r"(?:answers? to )?(?:the )?hints?\b", re.I)
POLL = re.compile(r"rate\b.*\bproblem", re.I)
CREDIT = re.compile(r"^[ \t]*(?:authors?|ideas?(?: & solution)?|full solution|preparation|analysis|editorial|problem credits|first (?:blood|to solve))[ \t]*:.*$", re.I | re.M)
PLACEHOLDER = re.compile(r"\s*(?:tb[ad]|to be (?:added|announced)|coming soon|tutorial is loading)[.!… ]*", re.I)
SHARED = re.compile(r"\s*(?:,|&|/|\+|;|and)\s*", re.I)     # between the headings of problems that share a text
NEEDS_HINTS = re.compile(r"\bread the hints?\b", re.I)      # in a solution: keep the hints
SHORT = 300                                                # characters; shorter texts are reported
CODE = re.compile(r"(?:.*\b)?(?:code|implementations?)\b", re.I)


@dataclass
class Section:
    title: str                     # spoiler title; "" = text outside any spoiler
    text: str = ""
    children: list["Section"] = field(default_factory=list)     # nested spoilers, positioned by a marker in text
    in_pre: int = 0                # how many non-space characters of text are in code blocks (<pre>)


class _Page(HTMLParser):
    """Collects problem id -> root Section from the blog post (the first div.ttypography)."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.problems: dict[str, Section] = {}
        self.titles: dict[str, str] = {}
        self.warnings: list[str] = []
        self.stack: list[tuple[str, str]] = []       # open tags: (tag, role)
        self.start: int | None = None                # stack depth of the blog post; -1 = already closed
        self.skip: int | None = None                 # stack depth of the skipped element
        self.sections: list[Section] = []            # open sections, innermost last
        self.buf: list[str] | None = None            # captures math, a spoiler title or a problem link

    def emit(self, s: str) -> None:
        if self.sections:
            self.sections[-1].text += s

    def handle_starttag(self, tag, attrs):
        a = {k: v or "" for k, v in attrs}
        cls = a.get("class", "").split()
        if tag in VOID:
            if self.start is not None and self.start >= 0 and self.skip is None:
                if tag in ("br", "hr"):
                    self.emit("\n")
                elif tag == "img" and self.sections:
                    self.warnings.append(f"{list(self.problems)[-1]}: image left out ({a.get('alt') or a.get('src', '')[:80]})")
            return
        role = ""
        if self.start is None and tag == "div" and "ttypography" in cls:
            self.start = len(self.stack)
        elif self.start is not None and self.start >= 0 and self.skip is None:
            if tag == "script":
                if a.get("type", "").startswith("math/tex"):
                    role, self.buf = ("display" if "mode=display" in a["type"] else "math"), []
                else:
                    self.skip = len(self.stack)
            elif tag == "style" or any(c.startswith(("MathJax", "MJX")) for c in cls):
                self.skip = len(self.stack)                       # rendered math; its LaTeX source follows
            elif "spoiler-title" in cls:
                role, self.buf = "title", []
            elif "spoiler" in cls:
                role = "spoiler"
                if self.sections:
                    sec = Section("")
                    self.emit(f"\n\0{len(self.sections[-1].children)}\0\n")
                    self.sections[-1].children.append(sec)
                    self.sections.append(sec)
                else:
                    role = ""
            elif tag == "a" and (m := PROBLEM_URL.search(a.get("href", ""))):
                role, self.buf = f"problem:{m[1] or m[2]}{m[3].upper()}", []
            elif tag == "li":
                self.emit("\n• ")
            elif tag in BLOCK:
                self.emit("\n")
                role = "pre" if tag == "pre" else ""
        self.stack.append((tag, role))

    def handle_endtag(self, tag):
        if tag in VOID or tag not in (t for t, _ in self.stack):
            return
        while self.stack:
            t, role = self.stack.pop()
            self.close(t, role)
            if t == tag:
                return

    def close(self, tag: str, role: str) -> None:
        depth = len(self.stack)
        if self.skip is not None:
            if depth == self.skip:
                self.skip = None
            return
        if self.start is None or self.start < 0:
            return
        if depth == self.start:
            self.start, self.sections = -1, []
            return
        if role == "spoiler":
            self.sections.pop()
        elif role:
            text, self.buf = "".join(self.buf or []), None
            if role == "math":
                self.emit(f"${text.strip()}$")
            elif role == "display":
                self.emit(f"$${text.strip()}$$")
            elif role == "title" and self.sections:
                self.sections[-1].title = text.strip()
            elif role.startswith("problem:"):
                pid = role[8:]
                # a heading links to the problem as "1988A - Title"; other links are ordinary text
                if re.match(rf"{pid}\s*[-–—]", text.strip(), re.I) and pid not in self.problems and len(self.sections) <= 1:
                    self.problems[pid] = Section("")
                    self.titles[pid] = re.sub(rf"^\s*{pid}\s*[-–—]\s*", "", text, flags=re.I).strip()
                    self.sections = [self.problems[pid]]
                else:
                    self.emit(text)
        elif tag in BLOCK:
            self.emit("\n")

    def handle_data(self, data):
        if self.start is None or self.start < 0 or self.skip is not None:
            return
        if self.buf is not None:
            self.buf.append(data)
        else:
            in_pre = any(r == "pre" for _, r in self.stack)
            self.emit(data if in_pre else re.sub(r"\s+", " ", data))
            if in_pre and self.sections:
                self.sections[-1].in_pre += _size(data)


def _size(text: str) -> int:
    return len(re.sub(r"\0\d+\0|\s", "", text))


def _left_out(sec: Section) -> bool:
    only_code = sec.in_pre and sec.in_pre == _size(sec.text) and all(_left_out(c) for c in sec.children)
    return bool(CODE.match(sec.title) or POLL.match(sec.title) or only_code)      # "Solution" may hold just the code


def _has_code(sec: Section) -> bool:
    """Is there a code block in the text that is kept?"""
    return bool(sec.in_pre) or any(_has_code(c) for c in sec.children if not _left_out(c))


def _all_text(sec: Section) -> str:
    return sec.text + "".join(_all_text(c) for c in sec.children)


def render(sec: Section) -> str:
    """Text of a problem (or section) without its code sections, and without hints if its solution stands alone."""
    has_solution = any(not HINT.match(c.title) and not _left_out(c) for c in sec.children)
    own = sec.text
    if not sec.title:                                                  # text outside the sections
        own = "".join(re.findall(r"\0\d+\0", own)) if has_solution else CREDIT.sub("", own)
    has_solution = has_solution or bool(re.sub(r"\0\d+\0", "", own).strip())
    needs_hints = any(NEEDS_HINTS.search(_all_text(c)) for c in sec.children if not HINT.match(c.title))

    def child(m: re.Match) -> str:
        c = sec.children[int(m[1])]
        if _left_out(c) or (HINT.match(c.title) and has_solution and not needs_hints):
            return ""
        return f"\n{c.title}\n{render(c)}\n"

    text = re.sub(r"\0(\d+)\0", child, own)
    text = re.sub(r"•[ \t]*\n\s*(?!•)", "• ", text)                     # <li><p>...
    lines = (re.sub(r"[ \t]+$", "", x) for x in text.replace("$$$", "$").split("\n"))
    out = "\n".join(x.lstrip(" ") if x.startswith(" ") and not x.startswith("  ") else x for x in lines if x.strip(" •"))
    return "" if PLACEHOLDER.fullmatch(out) else out


def parse_page(html: str) -> tuple[dict[str, dict], list[str]]:
    """(problem id -> {title, editorial}, warnings)"""
    page = _Page()
    page.feed(html)
    warnings = list(page.warnings)
    pids = list(page.problems)
    for pid, after in reversed(list(zip(pids, pids[1:]))):             # "E1, E2" headings: both get the text below them
        sec = page.problems[pid]
        if not sec.children and SHARED.fullmatch(sec.text):
            page.problems[pid] = page.problems[after]
    for pid, sec in page.problems.items():
        if _has_code(sec):
            warnings.append(f"{pid}: code block in the middle of text, kept; check that it is not the solution code")
        outside = CREDIT.sub("", re.sub(r"\0\d+\0", "\n", sec.text)).strip()
        if outside and any(not HINT.match(c.title) and not _left_out(c) for c in sec.children):
            warnings.append(f"{pid}: text outside the solution left out: {' '.join(outside.split())[:200]}")
    if m := re.search(r"saved from url=\(\d+\)\S+/topic/(\d+)/en(\d+)", html):      # one revision of the post
        latest = max(map(int, re.findall(rf"/topic/{m[1]}/en(\d+)", html)))
        if int(m[2]) < latest:
            warnings.append(f"outdated page: revision {m[2]} of {latest}; save https://codeforces.com/topic/{m[1]}/en{latest}")
    if "Tutorial is loading" in html:
        warnings.append("'Tutorial is loading' is on the page: some text was not loaded when it was saved")
    return {pid: {"title": page.titles[pid], "editorial": render(s)} for pid, s in page.problems.items()}, warnings


def page_url(html: str) -> str | None:
    m = re.search(r"saved from url=\(\d+\)(\S+)", html) or re.search(r'<link rel="canonical" href="([^"]+)"', html)
    return m[1] if m else None


def main(argv: list[str] | None = None) -> None:
    from fbloop.tasks.lcbpro.task import load_problems
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pages", nargs="*", type=Path, help="default: data/lcbpro/editorial_pages/*.html")
    ap.add_argument("--indices", nargs="+", default=["0-19"], help="within each difficulty, e.g. 0-19 25")
    ap.add_argument("--force", action="store_true", help="overwrite existing hints")
    ap.add_argument("--dry-run", action="store_true", help="print the extracted text, write nothing")
    a = ap.parse_args(argv)
    wanted = set(parse_indices(a.indices))
    known = {p["problem_id"]: p for p in load_problems().values()}
    for path in a.pages or sorted((lcb_root() / "editorial_pages").glob("*.htm*")):
        html = path.read_text(encoding="utf-8", errors="replace")
        editorials, warnings = parse_page(html)
        print(f"{path.name}: {len(editorials)} problems")
        for w in warnings:
            print(f"  WARNING {w}")
        for pid, ed in editorials.items():
            p, d = known.get(pid), ground_truth_dir(pid)
            if p is None:
                print(f"  {pid}: not in the LCB Pro pool, skipped")
                continue
            where, base = f"{pid} ({p['difficulty']} {p['index']})", BUILDS_ON.get(pid)
            if p["index"] not in wanted:
                print(f"  {where}: outside --indices, skipped")
                continue
            if not ed["editorial"] or (base and not editorials.get(base, {}).get("editorial")):
                print(f"  {where}: no text found for {pid if not ed['editorial'] else base}, skipped")
                continue
            if len(ed["editorial"]) < SHORT:
                print(f"  NOTE {where}: only {len(ed['editorial'])} characters, check that it is informative")
            text = build_hint(pid, editorials)
            if a.dry_run:
                print(f"  ----- {where}, {len(text)} chars\n{text}\n")
            elif (d / "hint.md").exists() and not a.force:
                print(f"  {where}: hint.md exists, kept")
            else:
                d.mkdir(parents=True, exist_ok=True)
                meta_path = d / "meta.json"
                meta = json.loads(meta_path.read_text()) if meta_path.exists() else {}
                meta.update(problem_id=pid, difficulty=p["difficulty"], index=p["index"], title=p["title"], link=p["link"])
                meta["hint"] = {"source": page_url(html), "saved_page": path.name, "kind": "official Codeforces editorial",
                                "problems": [x for x in (base, pid) if x], "known_gaps": None}
                meta.setdefault("solution", None)
                (d / "hint.md").write_text(text + "\n")
                meta_path.write_text(json.dumps(meta, indent=1, ensure_ascii=False) + "\n")
                print(f"  {where}: hint.md written ({len(text)} chars)")
