# mdlinkcheck

Validate internal links in a directory of Markdown files. Pure Python
standard library, Python 3.11+. External URLs are never fetched — this is a
fast, deterministic, offline check suitable for CI.

## Usage

```
python -m mdlinkcheck <directory> [--json] [--ignore GLOB]...
```

- `<directory>` — root scanned recursively for `*.md` files.
- `--json` — emit a machine-readable JSON report to stdout instead of the
  human-readable report.
- `--ignore GLOB` — fnmatch-style glob matched against each file's path
  relative to `<directory>` (forward slashes); may be repeated. Matching
  files are not scanned, but links *pointing at* them are still validated.

### Exit codes

| Code | Meaning |
|---|---|
| 0 | scan completed, no broken links |
| 1 | scan completed, one or more broken links |
| 2 | usage error (missing/nonexistent directory, unknown flag) |

## What is checked

Inside each scanned file (outside fenced code blocks):

- **Inline links and images** `[text](target)`, `![alt](target)`.
- **Reference links** `[text][label]` with definitions `[label]: target`
  (labels match case-insensitively).

Each target is classified:

- `http:`, `https:`, `mailto:` — skipped, counted in `links_skipped`.
- `[x]()` — broken, `empty-target`.
- `[x][label]` with no definition — broken, `undefined-reference`.
- Relative path — resolved against the containing file's directory; a file
  or a directory is a valid target; otherwise broken, `missing-file`.
- `#section` / `other.md#section` — the anchor must match a heading slug in
  the same / target file, otherwise `missing-anchor` (a missing target file
  reports `missing-file`).

Anchors come from ATX headings (`#`–`######`), slugified: strip, lowercase,
remove everything but `[a-z0-9 -]`, then each space becomes a hyphen
(`## FAQ & Help` → `#faq--help`).

## JSON report

```json
{
  "files_scanned": 3,
  "links_checked": 12,
  "links_skipped": 2,
  "broken": [
    {"file": "docs/a.md", "line": 4, "target": "gone.md", "reason": "missing-file"}
  ]
}
```

`broken` is sorted by (`file`, `line`); line numbers are 1-indexed;
`links_checked` excludes skipped external links.

## Scope limits (by design)

- Only the link forms above are detected: shortcut references (`[label]`),
  collapsed references (`[label][]`), `<angle-bracket>` targets, and links
  spanning multiple lines are not scanned.
- Fences use simplified rules: any line starting with ``` or `~~~` toggles
  code-block state (info strings allowed); CommonMark's indented-code and
  fence-length refinements are not modeled.
- No network access, no percent-decoding of targets, no duplicate-heading
  `-1`/`-2` slug suffixes.

## Development

```
python -m pytest tests/                 # unit tests
MDLC_REPO=$(pwd) python -m pytest test_acceptance.py   # acceptance suite
```

Module layout: `parser.py` (text → links/refdefs/headings), `checker.py`
(validation + lazy anchor index), `report.py` (JSON/human rendering),
`cli.py` (argparse + discovery), `model.py` (dataclasses), `slugs.py`
(anchor slug algorithm). Design rationale lives in
`ttmp/2026/07/04/MDLC-001--*/design-doc/`.
