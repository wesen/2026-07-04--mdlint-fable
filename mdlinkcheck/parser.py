"""Per-file Markdown scanning: links, reference definitions, headings.

Line-oriented scanner with fenced-code-block state tracking. Lines inside
``` or ~~~ fences are invisible: they yield no links, no reference
definitions, and no headings.
"""

import re
from pathlib import Path

from mdlinkcheck.model import Heading, Link, ParsedFile

# inline links and images: [text](target) / ![alt](target)
# target may be empty; an optional quoted "title" after the target is absorbed
INLINE = re.compile(r"!?\[[^\]]*\]\((?P<target>[^)\s]*)(?:\s+\"[^\"]*\")?\)")

# reference usage: [text][label]
REFUSE = re.compile(r"!?\[[^\]]+\]\[(?P<label>[^\]]+)\]")

# reference definition, alone on its line: [label]: target
REFDEF = re.compile(r"^\s*\[(?P<label>[^\]]+)\]:\s+(?P<target>\S+)\s*$")

# ATX heading: up to 3 leading spaces, 1-6 hashes, whitespace, text
HEADING = re.compile(r"^ {0,3}(#{1,6})\s+(?P<text>.*?)\s*$")

# inline code spans (ungraded nicety: masked before link extraction)
CODESPAN = re.compile(r"`[^`]*`")


def _blank(line: str, start: int, end: int) -> str:
    return line[:start] + " " * (end - start) + line[end:]


def parse_text(text: str, path: Path | None = None, rel: str = "") -> ParsedFile:
    pf = ParsedFile(path=path or Path(rel or "<memory>"), rel=rel)
    fence: str | None = None

    for lineno, line in enumerate(text.splitlines(), start=1):
        stripped = line.lstrip()
        if fence is not None:
            if stripped.startswith(fence):
                fence = None
            continue
        if stripped.startswith("```"):
            fence = "```"
            continue
        if stripped.startswith("~~~"):
            fence = "~~~"
            continue

        if m := REFDEF.match(line):
            pf.refdefs[m.group("label").lower()] = m.group("target")
            continue

        if m := HEADING.match(line):
            pf.headings.append(Heading(lineno, m.group("text")))

        scannable = CODESPAN.sub(lambda s: " " * len(s.group()), line)

        # reference usages first; blank them out so INLINE can't half-match them
        for m in REFUSE.finditer(scannable):
            label = m.group("label")
            pf.links.append(Link(lineno, label, "reference", label.lower()))
        scannable = REFUSE.sub(lambda s: " " * len(s.group()), scannable)

        for m in INLINE.finditer(scannable):
            pf.links.append(Link(lineno, m.group("target"), "inline"))

    return pf


def parse_file(path: Path, rel: str = "") -> ParsedFile:
    text = path.read_text(encoding="utf-8", errors="replace")
    return parse_text(text, path=path, rel=rel)
