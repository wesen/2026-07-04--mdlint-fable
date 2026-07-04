---
Title: mdlinkcheck analysis, design, and implementation guide
Ticket: MDLC-001
Status: active
Topics:
    - markdown
    - linting
    - cli
    - python
DocType: design-doc
Intent: long-term
Owners: []
RelatedFiles:
    - Path: README.md
      Note: Usage docs required by spec
    - Path: TASK.md.txt
      Note: Frozen specification the design implements
    - Path: mdlinkcheck/checker.py
      Note: Implements design §7.4
    - Path: mdlinkcheck/cli.py
      Note: Implements design §7.5-7.6
    - Path: mdlinkcheck/parser.py
      Note: Implements design §7.2-7.3
    - Path: test_acceptance.py
      Note: Held-out acceptance suite; every design decision is traced to its assertions
ExternalSources: []
Summary: Intern-oriented analysis, design, and step-by-step implementation guide for mdlinkcheck, a stdlib-only Python CLI that validates internal links in Markdown trees against a frozen contract (exit codes, JSON schema, slug algorithm).
LastUpdated: 2026-07-04T12:27:14.324813918-04:00
WhatFor: Onboarding an engineer to implement mdlinkcheck from scratch with full understanding of the frozen contract and its edge cases.
WhenToUse: Read before writing any code for MDLC-001; consult section 7 (pseudocode) and section 9 (phases) while implementing.
---



# mdlinkcheck — analysis, design, and implementation guide

## 1. Executive summary

`mdlinkcheck` is a Python command-line tool that scans a directory tree for
Markdown files and reports **internal** links that are broken: links to files
that don't exist, anchors (`#section`) that don't match any heading, reference
links (`[text][label]`) whose label is never defined, and links with empty
targets. External links (`http:`, `https:`, `mailto:`) are counted but never
checked — the tool never touches the network.

The task specification (`TASK.md.txt`) freezes four things that we may not
deviate from, because a held-out acceptance suite (`test_acceptance.py`)
invokes the tool as a black box and asserts on them:

1. The **invocation contract**: `python -m mdlinkcheck <directory> [--json] [--ignore GLOB]...`
2. The **exit codes**: `0` clean, `1` broken links found, `2` usage error.
3. The **JSON report schema** (four top-level keys, four keys per broken entry,
   fixed `reason` vocabulary, sorted output).
4. The **anchor slug algorithm** (a GitHub-compatible subset, specified
   character-by-character).

Everything else — module layout, human-readable output format, internal data
model — is ours to design. This document proposes a small six-module package
(`cli`, `model`, `parser`, `slugs`, `checker`, `report`), a two-pass
architecture (parse everything first, then validate), and a lazily built
anchor index so that ignored files can still serve as link targets. It walks
through every algorithm in pseudocode, records the design decisions that an
implementer might otherwise re-litigate, and maps each acceptance test to the
part of the design that satisfies it.

Constraints: **Python 3.11+, standard library only** (the machine here runs
Python 3.13.2, so 3.11+ features are safe). Tests must run via
`python -m pytest` (pytest is acceptable for the dev environment; it is not a
*runtime* dependency).

## 2. Problem statement and scope

Documentation trees rot: files get renamed, headings get reworded, and the
Markdown links pointing at them silently break. CI needs a fast, deterministic
gate that fails a build when internal links are broken, without flaky network
calls. That is the entire job of `mdlinkcheck`.

**In scope**

- Recursively find `*.md` files under a root directory.
- Detect inline links/images and reference-style links outside fenced code
  blocks.
- Classify each link (external / empty / reference / file / anchor) and
  validate the internal ones against the filesystem and a heading-derived
  anchor index.
- Emit either a human-readable report or a frozen-schema JSON report, and
  exit with the frozen exit code.

**Out of scope** (explicitly, per spec)

- Network validation of external URLs (`TASK.md.txt:44-46`).
- Inline code span handling — implementer's choice, ungraded (`TASK.md.txt:38`).
- Duplicate-heading `-1`/`-2` suffixes in slugs (`TASK.md.txt:68-69`).
- Setext headings (`Title\n=====`) — only ATX headings (`#`…`######`)
  produce anchors (`TASK.md.txt:60-61`).
- Any third-party runtime dependency (`TASK.md.txt:4`).

## 3. Current state of the repository (evidence)

The repo is a greenfield scaffold. As of commit `e934851` it contains:

| Path | What it is | Why it matters |
|---|---|---|
| `TASK.md.txt` | The frozen specification | Source of truth for every graded behavior |
| `test_acceptance.py` | Held-out acceptance suite (26 tests) | Black-box oracle; run with `MDLC_REPO=$(pwd) python -m pytest test_acceptance.py -v` |
| `ttmp/` | docmgr documentation workspace | This document lives here (ticket MDLC-001) |

There is **no implementation yet** — no `mdlinkcheck/` package, no README, no
unit tests. Everything in sections 6–10 below describes what we will build.

The acceptance suite is worth reading closely before writing code; it is the
most precise statement of intent we have. Key facts it pins down:

- It runs the tool **as a subprocess** with `cwd` set to the repo root:
  `[sys.executable, "-m", "mdlinkcheck", *args]` (`test_acceptance.py:22-29`).
  So the deliverable must be an importable package with a `__main__.py`,
  living at the top level of the repo.
- The scanned directory is a pytest `tmp_path` — an **absolute path outside
  the repo**. Never assume the scan root is the current working directory.
- JSON mode must print **only** JSON to stdout — the suite does
  `json.loads(r.stdout)` on the whole stream (`test_acceptance.py:32-35`).
  Any stray `print()` breaks every JSON test. Diagnostics go to stderr.
- Relative resolution is from the **containing file's directory**, not the
  scan root — `docs/a.md` linking to `sibling.md` must find
  `docs/sibling.md` (`test_acceptance.py:93-99`).
- A **directory** is a valid link target (`test_acceptance.py:109-113`).
- `links_skipped` counts external links and `links_checked` excludes them:
  3 external links → `links_skipped == 3`, `links_checked == 0`
  (`test_acceptance.py:203-216`).
- The slug edge case is tested exactly as specified: `## FAQ & Help` →
  `faq--help`, and the single-hyphen variant `faq-help` must be reported
  broken (`test_acceptance.py:140-148`).
- Ignored files are unscanned but remain valid link targets
  (`test_acceptance.py:287-299`).
- `broken` must be sorted by `(file, line)` across files
  (`test_acceptance.py:305-312`) and line numbers are 1-indexed
  (`test_acceptance.py:315-318`).
- Human mode just needs the broken target string to appear somewhere in
  stdout (`test_acceptance.py:328-332`).

## 4. Background for the new reader: how Markdown links actually work

If you have not written a Markdown tool before, four concepts carry this
whole project.

**Inline links and images.** `[text](target)` is a link; `![alt](target)` is
an image — identical for our purposes except for the leading `!`. The target
may be a URL (`https://…`), a relative path (`../img/pic.png`), a bare anchor
(`#section`), or a path plus anchor (`other.md#section`).

**Reference-style links.** Markdown lets authors separate the link usage from
the URL: `[text][label]` somewhere in prose, plus a *definition* line
`[label]: target` anywhere in the same file. Labels are case-insensitive
(`[x][RefLabel]` matches `[reflabel]: real.md` — `test_acceptance.py:247-259`).
A usage with no matching definition is itself an error
(`undefined-reference`). The spec only requires the two-part form
`[text][label]`; shortcut (`[label]`) and collapsed (`[label][]`) forms are
not graded — see Decision D6.

**Fenced code blocks.** Lines between a pair of ``` fences or `~~~` fences
are code, not prose. Links inside them must not be checked
(`TASK.md.txt:37-38`), and headings inside them must not produce anchors
(`TASK.md.txt:71`). This means link extraction cannot be a single regex over
the whole file — we need line-by-line state tracking.

**Anchors and slugs.** GitHub renders every heading with an `id` derived from
its text ("slugified"), so `## FAQ & Help` can be linked as `#faq--help`. Our
spec freezes a simplified version of GitHub's algorithm
(`TASK.md.txt:58-71`); getting it byte-for-byte right is graded.

## 5. Gap analysis

Starting from an empty repo, the gaps to close, in dependency order:

1. **Package skeleton** — `mdlinkcheck/` with `__init__.py` and `__main__.py`
   so `python -m mdlinkcheck` resolves at the repo root.
2. **CLI layer** — argument parsing with the frozen flags and exit-code
   discipline (usage errors → 2).
3. **Per-file Markdown parser** — extracts links, reference definitions, and
   headings, while tracking fenced-block state.
4. **Slug function** — the frozen four-step algorithm.
5. **Checker** — classification and validation of every extracted link,
   including a lazy anchor index for cross-file anchors.
6. **Reporter** — JSON (frozen schema) and human-readable output.
7. **Unit tests** — for the tricky parts named in the spec
   (`TASK.md.txt:103-106`): slugs, fence exclusion, reference links,
   relative resolution.
8. **README.md** — usage documentation (`TASK.md.txt:107`).

## 6. Proposed architecture

### 6.1 Pipeline overview

The tool is a straight-line pipeline. Two passes over the data keep the logic
simple: pass 1 parses every scanned file into plain data; pass 2 validates
links, pulling anchor sets for *target* files on demand (targets may be files
that were never scanned, e.g. ignored ones).

```
             ┌─────────────────────────────────────────────────────────┐
             │                    cli.py (main)                        │
             │  argparse → validate <directory> → exit-code mapping    │
             └───────────────┬─────────────────────────────────────────┘
                             │ root: Path, ignores: list[str]
                             ▼
             ┌─────────────────────────────────────────────────────────┐
   PASS 0    │  discover_files(root, ignores)                          │
             │  root.rglob("*.md") − fnmatch(relpath, ignore-globs)    │
             └───────────────┬─────────────────────────────────────────┘
                             │ list[Path]  (sorted, deterministic)
                             ▼
             ┌─────────────────────────────────────────────────────────┐
   PASS 1    │  parser.parse_file(path) → ParsedFile                   │
             │  per line: fence state ▸ ref defs ▸ inline links        │
             │            ▸ reference links ▸ headings                 │
             └───────────────┬─────────────────────────────────────────┘
                             │ list[ParsedFile]
                             ▼
             ┌─────────────────────────────────────────────────────────┐
   PASS 2    │  checker.check(parsed_files, root) → Report             │
             │  classify each link ▸ resolve paths ▸ anchor index      │
             │  (anchor index parses target files lazily, even if      │
             │   they were ignored or outside the scan set)            │
             └───────────────┬─────────────────────────────────────────┘
                             │ Report
                             ▼
             ┌─────────────────────────────────────────────────────────┐
   OUTPUT    │  report.to_json(report) | report.to_human(report)       │
             │  stdout only; exit 0 or 1                               │
             └─────────────────────────────────────────────────────────┘
```

### 6.2 Module layout

```
mdlinkcheck/
├── __init__.py      # version string, nothing else
├── __main__.py      # from .cli import main; raise SystemExit(main())
├── cli.py           # argparse, file discovery, orchestration, exit codes
├── model.py         # dataclasses: Link, Heading, ParsedFile, Broken, Report
├── parser.py        # parse_file / parse_text: links + refdefs + headings + fences
├── slugs.py         # slugify(heading_text) -> str   (frozen algorithm)
├── checker.py       # classify + validate; AnchorIndex with lazy cache
└── report.py        # to_json(Report) -> str, to_human(Report) -> str
tests/
├── test_slugs.py
├── test_parser.py       # fences, inline, reference, line numbers
├── test_checker.py      # relative resolution, anchors, ignore semantics
└── test_cli.py          # exit codes, JSON schema smoke test
README.md
```

Module dependency graph (arrows mean "imports"):

```
__main__ ──▶ cli ──▶ parser ──▶ model
              │         │
              │         └─────▶ slugs (for nothing; parser stays slug-free)
              ├──────▶ checker ─▶ parser, slugs, model
              └──────▶ report ──▶ model
```

Rationale for the split (spec asks for "parsing, resolution, reporting
separable", `TASK.md.txt:102`): the parser knows nothing about the
filesystem; the checker knows nothing about regexes; the reporter knows
nothing about either. Each seam is a plain-data boundary, which is exactly
where unit tests attach.

### 6.3 Data model (`model.py`)

Plain dataclasses; no behavior beyond construction.

```python
from dataclasses import dataclass
from pathlib import Path

@dataclass(frozen=True)
class Link:
    line: int          # 1-indexed line where the usage occurs
    target: str        # raw target as written, or "" for [x]()
    kind: str          # "inline" | "reference"
    label: str | None  # lowercased label, reference links only

@dataclass(frozen=True)
class Heading:
    line: int
    text: str          # raw heading text after '#'s, stripped

@dataclass
class ParsedFile:
    path: Path                     # absolute path of the scanned file
    rel: str                       # path relative to root, forward slashes
    links: list[Link]
    refdefs: dict[str, str]        # lowercased label -> raw target
    headings: list[Heading]

@dataclass(frozen=True)
class Broken:
    file: str    # rel path, forward slashes
    line: int
    target: str  # raw target as written (reference links: see Decision D7)
    reason: str  # "missing-file" | "missing-anchor" | "undefined-reference" | "empty-target"

@dataclass
class Report:
    files_scanned: int
    links_checked: int
    links_skipped: int
    broken: list[Broken]           # sorted by (file, line)
```

`Link.label` is stored lowercased at parse time so the checker never worries
about case again; `refdefs` keys are lowercased for the same reason
(case-insensitive matching, `TASK.md.txt:35`).

## 7. Key algorithms in detail (pseudocode)

### 7.1 The slug algorithm (`slugs.py`) — FROZEN, get it exact

Spec steps (`TASK.md.txt:63-67`): strip → lowercase → drop every char that is
not `[a-z0-9 -]` → replace each space with a hyphen. Consecutive spaces
produce consecutive hyphens; do **not** collapse them.

```python
import re

_DROP = re.compile(r"[^a-z0-9 -]")

def slugify(text: str) -> str:
    s = text.strip().lower()
    s = _DROP.sub("", s)      # remove, don't replace with space
    return s.replace(" ", "-")
```

Worked example, character by character: `"FAQ & Help"` → strip (no-op) →
lower `"faq & help"` → remove `&` (not in the keep set) leaving `"faq  help"`
(two spaces: the ones that flanked `&` both survive) → replace spaces →
`"faq--help"`. The acceptance suite checks both that `faq--help` resolves and
that `faq-help` does **not** (`test_acceptance.py:140-148`), so a "collapse
whitespace" instinct here fails the suite.

More traps the algorithm implies:

- Lowercase **before** filtering, or every uppercase letter gets deleted
  instead of lowercased.
- The keep-set includes the hyphen, so `## pre-existing` → `pre-existing`.
- Unicode letters (`é`, `ß`) are *removed* — this deliberately diverges from
  real GitHub, but the spec's step 3 says "not a lowercase letter, digit,
  space, or hyphen" and the frozen subset wins.
- Trailing `#`s or stray `#` inside heading text survive the heading parse
  (only the leading marks are stripped — parse `^(#{1,6})\s+(.*)$` and slug
  group 2) but are then removed by step 3 anyway.

### 7.2 Fence tracking + line classification (`parser.py`)

The parser walks the file line by line, keeping one piece of state: are we
inside a fenced block, and if so which marker opened it. A fence opens on a
line whose stripped form starts with three backticks or `~~~`, and closes on
the next line starting with the **same** marker type.

```
state: fence = None            # None | "```" | "~~~"

for lineno, line in enumerate(lines, start=1):
    stripped = line.lstrip()
    if fence is not None:
        if stripped.startswith(fence): fence = None
        continue                        # everything inside a fence is invisible
    if stripped.startswith("```"): fence = "```"; continue
    if stripped.startswith("~~~"): fence = "~~~"; continue

    # --- prose line: extract everything ---
    if m := REFDEF.match(line):         # [label]: target  (whole line)
        refdefs[m.group("label").lower()] = m.group("target")
        continue                        # a definition line is not a usage
    if m := HEADING.match(line):        # ATX heading
        headings.append(Heading(lineno, m.group("text")))
    line2 = mask_code_spans(line)       # optional, ungraded (see below)
    line3 = extract_reference_usages(line2, lineno, links)   # blanks matches
    extract_inline_links(line3, lineno, links)
```

Notes:

- The opening-fence line may carry an info string (like ` ```markdown `) —
  that is why we match `startswith`, not equality (`test_acceptance.py:186`).
- An unclosed fence simply swallows the rest of the file; that matches
  CommonMark behavior and is safe here.
- CommonMark also requires the closing fence to be at least as long as the
  opener and allows up to 3 leading spaces; the acceptance suite never tests
  those refinements. `startswith` on the stripped line is sufficient and
  simpler (see Decision D5).
- `mask_code_spans(line)` replaces `` `…` `` spans with spaces before link
  extraction. The spec says inline code handling is ungraded
  (`TASK.md.txt:38`); masking is cheap and reduces false positives, so we do
  it, but nothing depends on it.

### 7.3 Link extraction regexes

Extraction is regex-based per prose line. The two usage patterns can overlap
(`[a][b]` vs `[a](x)` shapes share brackets), so extraction runs in two
passes and the first pass **blanks out** its matches (replaces them with
spaces of equal length) before the second pass runs — blanking preserves
column positions and is much easier to reason about than lookarounds.

```python
# inline links and images: [text](target)  /  ![alt](target)
#   - target may be empty → the empty-target case
#   - optional "title" after the target is absorbed, not captured
INLINE = re.compile(r"!?\[[^\]]*\]\((?P<target>[^)\s]*)(?:\s+\"[^\"]*\")?\)")

# reference usage: [text][label]   (label non-empty)
REFUSE = re.compile(r"!?\[[^\]]+\]\[(?P<label>[^\]]+)\]")

# reference definition, alone on its line: [label]: target
REFDEF = re.compile(r"^\s*\[(?P<label>[^\]]+)\]:\s*(?P<target>\S+)\s*$")

# ATX heading: 1-6 hashes, a space, then text
HEADING = re.compile(r"^(#{1,6})\s+(?P<text>.*?)\s*$")
```

Practical guidance for the implementer:

- Run `REFUSE` first, record each usage, blank its span, then run `INLINE`
  on the blanked line. This prevents `[text][label]` from being half-eaten
  by the inline pattern.
- `INLINE`'s target group `[^)\s]*` deliberately excludes whitespace so an
  optional `"title"` after the target doesn't leak into it. The empty target
  `[x]()` matches with target `""` — exactly what we need for
  `empty-target` (`test_acceptance.py:222-226`).
- The `HEADING` regex requires whitespace after the hashes, which excludes
  lines like `#!/usr/bin/env` and matches GitHub's ATX rule.
- Line numbers come from `enumerate(lines, start=1)` — 1-indexed as frozen
  (`TASK.md.txt:84`, `test_acceptance.py:315-318`). A line may contain
  several links; each gets the same line number.

### 7.4 Classification and validation (`checker.py`)

For each `Link` in each `ParsedFile`, in file order then line order:

```
def check_link(link, pfile, root, anchors: AnchorIndex, report):
    target = link.target
    if link.kind == "reference":
        defn = pfile.refdefs.get(link.label)
        if defn is None:
            broken(pfile.rel, link.line, link.target, "undefined-reference")
            report.links_checked += 1
            return
        target = defn                      # validate the definition's target

    if target == "":
        broken(..., "empty-target"); report.links_checked += 1; return

    if target.startswith(("http:", "https:", "mailto:")):
        report.links_skipped += 1; return  # never checked, never counted

    path_part, sep, fragment = target.partition("#")
    report.links_checked += 1

    if path_part == "":                    # "#section" → same-file anchor
        if fragment not in anchors.anchors_of(pfile.path):
            broken(..., "missing-anchor")
        return

    resolved = (pfile.path.parent / path_part).resolve()
    if not resolved.exists():              # file OR directory both fine
        broken(..., "missing-file"); return
    if sep == "#":                         # "other.md#section"
        if fragment not in anchors.anchors_of(resolved):
            broken(..., "missing-anchor")
    # plain existing file/dir: OK, nothing to report
```

Counting rules encoded above, straight from the spec (`TASK.md.txt:91-93`):
every non-external link outcome — valid, `missing-file`, `missing-anchor`,
`undefined-reference`, `empty-target` — increments `links_checked`; only
externals increment `links_skipped`. The acceptance test with 3 externals
asserts `links_checked == 0` (`test_acceptance.py:215-216`), confirming
skipped links are not counted as checked. Note the precedence baked into the
ordering: for `gone.md#section`, the existence check fires first, so the
reason is `missing-file`, not `missing-anchor` (`test_acceptance.py:151-155`).

**The anchor index** is the one component with a cache, because multiple
links may point into the same target file, and the target may be a file we
never scanned (ignored, or reachable via `..` outside the tree):

```python
class AnchorIndex:
    def __init__(self):
        self._cache: dict[Path, frozenset[str]] = {}

    def anchors_of(self, path: Path) -> frozenset[str]:
        key = path.resolve()
        if key not in self._cache:
            try:
                headings = parse_file(key).headings   # reuses fence logic!
            except OSError:
                headings = []
            self._cache[key] = frozenset(slugify(h.text) for h in headings)
        return self._cache[key]
```

Reusing `parser.parse_file` for anchor extraction automatically gives us
"headings inside fences produce no anchors" (`TASK.md.txt:71`,
`test_acceptance.py:158-173`) with zero extra code — one parser, two
consumers.

### 7.5 File discovery and `--ignore` semantics (`cli.py`)

```python
def discover(root: Path, ignores: list[str]) -> list[Path]:
    files = sorted(p for p in root.rglob("*.md") if p.is_file())
    kept = []
    for p in files:
        rel = p.relative_to(root).as_posix()     # forward slashes, always
        if not any(fnmatch.fnmatch(rel, g) for g in ignores):
            kept.append(p)
    return kept
```

Three subtleties, all graded:

- Globs match the path **relative to `<directory>` with forward slashes**
  (`TASK.md.txt:19-20`). `Path.as_posix()` guarantees the separator on any
  OS. `fnmatch.fnmatch` is the literal reading of "fnmatch-style glob".
- Ignoring affects **scanning only**. `drafts/skip.md` matched by
  `--ignore 'drafts/*'` is not parsed for its own links
  (`test_acceptance.py:287-292`), but a link *to* `drafts/skip.md` is still
  validated normally and is valid because the file exists
  (`test_acceptance.py:295-299`). Our design gets this for free: existence
  checks hit the filesystem directly, and the anchor index parses target
  files independently of the scan set.
- Sort the discovered list so iteration order — and therefore the `broken`
  array before its final sort — is deterministic across filesystems
  (`rglob` order is OS-dependent).

### 7.6 CLI, usage errors, and exit codes (`cli.py`)

```python
def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="mdlinkcheck", ...)
    ap.add_argument("directory")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--ignore", action="append", default=[], metavar="GLOB")
    args = ap.parse_args(argv)          # unknown flag → argparse exits 2 ✓

    root = Path(args.directory)
    if not root.is_dir():
        print(f"error: not a directory: {root}", file=sys.stderr)
        return 2                         # nonexistent dir → 2 ✓

    report = run_scan(root, args.ignore)
    out = to_json(report) if args.json else to_human(report)
    print(out)
    return 1 if report.broken else 0
```

A convenient stdlib fact: `argparse` already calls `sys.exit(2)` on unknown
flags and missing positionals, which is exactly the frozen usage-error code
(`TASK.md.txt:23-27`, `test_acceptance.py:68-70`). We only add the explicit
check for a nonexistent/non-directory path. All error text goes to
**stderr** so JSON mode stays parseable.

`__main__.py` is two lines:

```python
from mdlinkcheck.cli import main
raise SystemExit(main())
```

### 7.7 Reporting (`report.py`)

JSON mode — schema frozen at `TASK.md.txt:73-93`:

```python
def to_json(r: Report) -> str:
    return json.dumps({
        "files_scanned": r.files_scanned,
        "links_checked": r.links_checked,
        "links_skipped": r.links_skipped,
        "broken": [
            {"file": b.file, "line": b.line, "target": b.target, "reason": b.reason}
            for b in sorted(r.broken, key=lambda b: (b.file, b.line))
        ],
    }, indent=2)
```

Sort key is the tuple `(file, line)` ascending (`TASK.md.txt:93`,
`test_acceptance.py:305-312`) — plain string comparison on the relative path
is what "file ascending" means; sort the `rel` strings, not Path objects.

Human mode is unfrozen; the only hard requirement is that broken targets are
named in stdout (`test_acceptance.py:328-332`). Proposed format:

```
mdlinkcheck: 3 files scanned, 12 links checked, 2 skipped, 1 broken

  docs/a.md:4  gone.md  [missing-file]
```

## 8. Decision records

### Decision D1: line-oriented regex scanner, not a Markdown parser

- **Context:** Stdlib-only rules out `markdown-it`/`mistune`. Options are a
  hand-rolled CommonMark-ish tokenizer or a line scanner with targeted
  regexes.
- **Options considered:** (a) full inline tokenizer with bracket matching;
  (b) rendering to HTML and walking it with `html.parser` — impossible,
  nothing renders Markdown in the stdlib; (c) line scanner + fence state +
  regexes.
- **Decision:** (c).
- **Rationale:** The graded grammar is tiny and line-local: fences, ATX
  headings, `[..](..)`, `[..][..]`, `[..]: ..`. Every acceptance test is
  expressible line-by-line. A tokenizer is a week of edge cases for zero
  graded benefit.
- **Consequences:** Exotic Markdown (links spanning lines, nested brackets in
  link text) may be missed; acceptable and documented in §11. Must be careful
  that the two usage regexes don't double-match (blanking pass, §7.3).
- **Status:** accepted

### Decision D2: two-pass architecture (parse all, then check)

- **Context:** Validation needs cross-file information (anchor sets of target
  files); when do we compute it?
- **Options considered:** (a) single streaming pass that validates each link
  as it is parsed; (b) parse-everything-then-check.
- **Decision:** (b).
- **Rationale:** Both do the same total work (anchor lookups are lazy either
  way), but (b) gives a clean testable seam: `parse_file` is pure text→data,
  `check` is data+filesystem→report. Counting (`files_scanned`) and
  deterministic ordering also fall out naturally.
- **Consequences:** Whole-tree link data is held in memory — trivial for doc
  trees (a 10k-file tree is a few MB). No early exit on the first broken
  link, which the contract doesn't want anyway (it wants a full report).
- **Status:** accepted

### Decision D3: lazy anchor index keyed by resolved absolute path

- **Context:** Anchor validation must work for target files that were ignored
  (`test_acceptance.py:295-299` proves targets are independent of the scan
  set) or that live outside the root via `../`.
- **Options considered:** (a) pre-build anchors for all *scanned* files and
  fail lookups for others; (b) pre-scan every `.md` in the tree regardless of
  ignores, just for anchors; (c) lazy per-target parse with a cache.
- **Decision:** (c).
- **Rationale:** (a) is simply wrong for ignored/outside targets. (b) does
  wasted work and still misses `../`-reachable files outside the root. (c) is
  correct for all cases and touches only files that anchors actually point
  at. Keying by `Path.resolve()` deduplicates `docs/../b.md` vs `b.md`.
- **Consequences:** A target file can be parsed twice (once as a scanned
  file, once for anchors). Acceptable; if it ever matters, seed the cache
  from pass-1 results.
- **Status:** accepted

### Decision D4: `Path.resolve()` + `exists()` for target resolution

- **Context:** Spec: resolve relative to the containing file's directory;
  file OR directory acceptable as target (`TASK.md.txt:49-52`).
- **Options considered:** (a) `os.path.normpath` + `os.path.exists`;
  (b) `(file.parent / target).resolve()` + `Path.exists()`.
- **Decision:** (b), with `resolve()` used for cache keys and existence
  checks only — the report always prints the raw written target.
- **Rationale:** `resolve()` collapses `..` segments and symlinks
  consistently; `exists()` is true for files and dirs alike, matching
  `test_acceptance.py:109-113`. Pure-`pathlib` keeps the code uniform.
- **Consequences:** A link that escapes the root (`../../elsewhere.md`) is
  judged by real filesystem existence — the spec never restricts targets to
  the root, so this is the faithful reading. Broken symlinks report
  `missing-file` (`exists()` is False), a sane default.
- **Status:** accepted

### Decision D5: simplified fence rules (`startswith`, any indent, info strings OK)

- **Context:** CommonMark fences have refinements (≤3 leading spaces, closer
  at least as long as the opener, no info string on the closer).
- **Options considered:** full CommonMark fence rules vs. marker-prefix
  matching on the stripped line.
- **Decision:** stripped-line `startswith` on the three-char marker, same
  marker type required to close.
- **Rationale:** The suite's fences are all column-0 plain fences with at
  most an info string on the opener (`test_acceptance.py:179-197`). The
  simplification cannot mishandle any graded input, and it's six lines.
- **Consequences:** A 4-space-indented "fence" (which CommonMark treats as an
  indented code block) toggles state here; harmless for grading, noted in
  §11 as a known divergence.
- **Status:** accepted

### Decision D6: graded-grammar-first link syntax; ungraded forms ignored

- **Context:** Markdown has shortcut refs `[label]`, collapsed refs
  `[label][]`, angle-bracket targets `<url>`, balanced-paren targets, quoted
  titles.
- **Options considered:** chase CommonMark coverage vs. implement exactly the
  spec's enumerated forms (`TASK.md.txt:31-35`) and stay predictable.
- **Decision:** implement inline `[t](x)` (+ `![t](x)`), reference usage
  `[t][label]`, definition `[label]: x`; absorb an optional `"title"` in
  inline targets; ignore shortcut/collapsed refs and `<>`-wrapped targets.
- **Rationale:** The spec's "What counts as a link" section is exhaustive and
  frozen; every additional form risks false positives on prose like `[sic]`
  or task-list brackets. Predictability beats coverage in a linter.
- **Consequences:** Some real-world broken links (shortcut refs) pass
  unnoticed; documented in README as a scope limit.
- **Status:** accepted

### Decision D7: what `target` means in the report for reference links

- **Context:** For `[x][nodef]` there is no target URL — what goes in the
  JSON `target` field? And for `[x][r]` + `[r]: void.md`, is `target` the
  label or `void.md`?
- **Options considered:** (a) always the raw *usage* text; (b) the label for
  `undefined-reference`, and the definition's target for everything
  downstream of a resolved definition.
- **Decision:** (b): `undefined-reference` reports the label as written
  (e.g. `nodef`); once a definition resolves, validation and reporting use
  the definition's target (`void.md`), which is "the raw link target as
  written" in the definition (`TASK.md.txt:85`).
- **Rationale:** The suite asserts `reason` but not `target` for reference
  cases (`test_acceptance.py:262-281`), so both options pass; (b) gives the
  most actionable message — `void.md  missing-file` tells you what to fix.
- **Consequences:** None graded; recorded so the choice isn't re-litigated.
- **Status:** accepted

## 9. Implementation plan (phased, file-level)

Work in this order; each phase ends green and committable.

**Phase 1 — skeleton and CLI contract** (~1h)

1. Create `mdlinkcheck/__init__.py` (`__version__ = "0.1.0"`) and
   `mdlinkcheck/__main__.py` (§7.6).
2. Write `cli.py` with argparse per §7.6, a stub `run_scan` returning an
   empty `Report`, and `report.py` with `to_json`/`to_human`.
3. Verify by hand from the repo root: `python -m mdlinkcheck . --json`
   prints the empty schema and exits 0; `python -m mdlinkcheck /nope` exits
   2; `python -m mdlinkcheck . --bogus` exits 2. (`echo $?` after each.)

**Phase 2 — model + slugs + parser** (~2h)

4. `model.py` dataclasses (§6.3).
5. `slugs.py` (§7.1) with `tests/test_slugs.py` — include the `FAQ & Help`
   case, uppercase, unicode removal, hyphen preservation, double spaces.
6. `parser.py` (§7.2–7.3): `parse_text(text) -> ParsedFile` (path-free core
   for tests) plus `parse_file(path)` wrapper. `tests/test_parser.py` covers
   fence exclusion (both markers, info strings, unclosed fence), refdef
   extraction and lowercasing, inline + image + empty targets, multiple
   links on one line, 1-indexed line numbers.

**Phase 3 — checker** (~2h)

7. `checker.py`: `AnchorIndex` (§7.4) and `check(parsed_files, root)`.
   `tests/test_checker.py` covers: sibling-relative resolution (mirror
   `test_acceptance.py:93-99`), `..` traversal, directory target, same-file
   anchor hit/miss, cross-file anchor hit/miss, `missing-file` precedence
   over `missing-anchor`, external skip counting, undefined reference,
   reference-to-missing-file.
8. Wire `run_scan` in `cli.py`: discover (§7.5) → parse → check → Report.

**Phase 4 — acceptance and docs** (~1h)

9. Run the held-out suite:
   `MDLC_REPO=/home/manuel/code/wesen/2026-07-04--mdlint-fable python -m pytest test_acceptance.py -v`.
   Fix divergences; every failure maps to a section of this document.
10. Write `README.md`: what it checks, invocation, flags, exit codes, JSON
    schema example, known scope limits (D5/D6 divergences).
11. Final pass: `python -m pytest` runs unit + acceptance tests clean.

Definition of done: all 26 acceptance tests pass from a subprocess at the
repo root, unit tests pass, README documents usage, and no third-party
imports exist anywhere under `mdlinkcheck/` (verify with
`grep -rn "^import\|^from" mdlinkcheck/` — stdlib only).

## 10. Testing and validation strategy

Two layers, mirroring the two audiences:

1. **Unit tests** (ours, `tests/`): pin the tricky internals the spec calls
   out (`TASK.md.txt:103-106`). Keep them filesystem-light — `parse_text`
   takes a string; only `test_checker.py` touches `tmp_path`.
2. **Acceptance tests** (held-out, `test_acceptance.py`): black-box contract.
   Never edit this file; treat every assertion as frozen law. Run with the
   `MDLC_REPO` env var pointing at the repo root.

Traceability — each frozen behavior and the test that enforces it:

| Frozen behavior | Spec | Acceptance test |
|---|---|---|
| exit 0/1/2 | `TASK.md.txt:23-27` | `test_acceptance.py:48-70` |
| resolve from containing file | `TASK.md.txt:49-52` | `test_acceptance.py:93-99` |
| directory target valid | `TASK.md.txt:51` | `test_acceptance.py:109-113` |
| slug `faq--help` | `TASK.md.txt:63-69` | `test_acceptance.py:140-148` |
| missing-file beats missing-anchor | `TASK.md.txt:55-56` | `test_acceptance.py:151-155` |
| fenced links/headings ignored | `TASK.md.txt:37,71` | `test_acceptance.py:158-197` |
| externals skipped, not checked | `TASK.md.txt:44-46,91-92` | `test_acceptance.py:203-216` |
| empty target | `TASK.md.txt:47` | `test_acceptance.py:222-226` |
| case-insensitive ref labels | `TASK.md.txt:35` | `test_acceptance.py:247-259` |
| ignore = scan-only filter | `TASK.md.txt:19-21` | `test_acceptance.py:287-299` |
| sort + 1-indexed lines + schema keys | `TASK.md.txt:84,93` | `test_acceptance.py:305-325` |
| human output names targets | `TASK.md.txt:95-99` | `test_acceptance.py:328-332` |

Manual smoke checks worth doing once: run against this very repo's `ttmp/`
tree (real-world Markdown with YAML frontmatter), and against a directory
containing a non-UTF-8 file (read with `errors="replace"` so the tool never
crashes on bad bytes — see §11).

## 11. Risks, alternatives, and open questions

- **Encoding:** spec is silent. Read files as UTF-8 with
  `errors="replace"`; a crash on one weird file must not take down the whole
  scan. Low risk, ungraded.
- **YAML frontmatter:** files in `ttmp/` start with `---` blocks. Our scanner
  treats those lines as prose; a frontmatter line could theoretically look
  like a refdef. No graded impact; acceptable noise, noted for future work.
- **CommonMark divergences (accepted):** indented fences toggle state (D5);
  multi-line links invisible (D1); shortcut refs invisible (D6). Each is
  documented in the README so users aren't surprised.
- **Fragment case sensitivity (open, low risk):** slugs are lowercase by
  construction; should `other.md#FAQ--Help` match? The suite never tests
  uppercase fragments. Faithful reading: compare the fragment **as written**
  against the slug set (no lowercasing of the fragment), since the spec
  defines only how anchors are *generated*. Revisit if a grader disagrees —
  a one-line change either way.
- **URL-encoded targets (`a%20b.md`) (open, ungraded):** the spec never
  mentions percent-decoding; do none. Raw string comparison keeps `target`
  "as written" round-tripping into the report.
- **Windows paths:** `as_posix()` everywhere for report/glob strings makes
  the tool portable, but grading happens on Linux; low priority.
- **Alternative considered and rejected:** shipping a single-file
  `mdlinkcheck.py` module instead of a package. `python -m mdlinkcheck`
  works for both, but the spec's "sensible module structure" expectation
  (`TASK.md.txt:102`) and testability argue for the package.

## 12. References

- `/home/manuel/code/wesen/2026-07-04--mdlint-fable/TASK.md.txt` — frozen
  specification (invocation `:9-13`, exit codes `:23-27`, link taxonomy
  `:29-56`, slug algorithm `:58-71`, JSON schema `:73-93`, quality bar
  `:101-107`).
- `/home/manuel/code/wesen/2026-07-04--mdlint-fable/test_acceptance.py` —
  held-out acceptance suite; 26 tests; run with
  `MDLC_REPO=<repo> python -m pytest test_acceptance.py -v`.
- Planned implementation files (do not exist yet):
  `mdlinkcheck/{__init__,__main__,cli,model,parser,slugs,checker,report}.py`,
  `tests/test_{slugs,parser,checker,cli}.py`, `README.md`.
- Python stdlib APIs relied on: `argparse` (usage-error exit 2 built in),
  `pathlib.Path` (`rglob`, `relative_to`, `as_posix`, `resolve`, `exists`),
  `fnmatch.fnmatch`, `re`, `json.dumps`, `dataclasses`.
- CommonMark spec (background only, not authoritative here):
  https://spec.commonmark.org/ — fenced code blocks §4.5, ATX headings §4.2,
  links §6.3.
