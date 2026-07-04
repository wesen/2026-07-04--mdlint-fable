---
Title: Investigation diary
Ticket: MDLC-001
Status: active
Topics:
    - markdown
    - linting
    - cli
    - python
DocType: reference
Intent: long-term
Owners: []
RelatedFiles:
    - Path: TASK.md.txt
      Note: Spec analyzed in Step 1
    - Path: mdlinkcheck/checker.py
      Note: Validation + lazy AnchorIndex (Step 4)
    - Path: mdlinkcheck/cli.py
      Note: |-
        Argparse
        Argparse + discovery + exit codes (Step 4)
    - Path: mdlinkcheck/parser.py
      Note: Fence state machine + link/refdef/heading extraction (Step 4)
    - Path: test_acceptance.py
      Note: Acceptance suite whose edge cases drove the guide
ExternalSources: []
Summary: 'Chronological diary of the MDLC-001 investigation: ticket setup, spec/acceptance-suite analysis, design-guide authoring, bookkeeping, and reMarkable delivery.'
LastUpdated: 2026-07-04T12:27:14.381425721-04:00
WhatFor: Continuation-friendly record of how the mdlinkcheck design guide was produced and what to check when reviewing it.
WhenToUse: Read when resuming MDLC-001 work or reviewing the design guide's provenance.
---




# Diary

## Goal

Record the investigation and authoring work for MDLC-001: creating the ticket
workspace, analyzing the frozen `mdlinkcheck` spec and its held-out acceptance
suite, writing the intern-oriented design/implementation guide, and delivering
the bundle to reMarkable. No implementation code was written in this ticket
phase — the deliverable is the guide an implementer will follow.

## Step 1: Ticket creation and evidence gathering

Started from a greenfield repo containing only `TASK.md.txt` (the frozen
spec), `test_acceptance.py` (a held-out black-box suite), and an initialized
but empty docmgr workspace (`docmgr status --summary-only` reported
`tickets=0 docs=0`). Created ticket MDLC-001 with a design doc and this diary,
then read both source files end to end before writing anything.

The single most important discovery of this step: the acceptance suite is a
richer spec than the spec. It pins down behaviors the prose only implies —
subprocess invocation with `cwd` at the repo root, `json.loads` over the
entire stdout stream (so stdout must be pure JSON in `--json` mode), and the
`faq--help` double-hyphen slug case that kills any "collapse whitespace"
implementation.

### Prompt Context

**User prompt (verbatim):** "Create a new docmgr ticket to implement @TASK.md.txt . Create  a detailed analysis / design / implementation guide that is for a new intern, explaining all the parts of the system needed to understand what it is, with prose paragraphs and bullet point sand pseudocode and diagrams and api references and file references. It should be very clear and technical. Store in the ticket and the nupload to remarkable. Keep a diary as you work and commit at appropriate intervals."

**Assistant interpretation:** Set up a docmgr ticket for the mdlinkcheck task,
author a comprehensive intern-ready analysis/design/implementation guide as a
ticket document (prose + bullets + pseudocode + diagrams + API/file
references), maintain this diary, commit incrementally, and upload the final
docs to reMarkable. The implementation itself is a follow-up, guided by the
document.

**Inferred user intent:** Produce onboarding-quality documentation so that a
new engineer can implement mdlinkcheck correctly against the frozen contract
without re-deriving the edge cases, and have the material readable on the
reMarkable tablet.

**Commit (code):** e934851 — ":sparkles: Add mdlinkcheck task spec, acceptance suite, and MDLC-001 ticket scaffold"

### What I did

- `docmgr ticket create-ticket --ticket MDLC-001 --title "Implement mdlinkcheck — Markdown internal link checker" --topics markdown,linting,cli,python`
- `docmgr doc add --ticket MDLC-001 --doc-type design-doc --title "mdlinkcheck analysis, design, and implementation guide"`
- `docmgr doc add --ticket MDLC-001 --doc-type reference --title "Investigation diary"`
- Read `TASK.md.txt` (107 lines) and `test_acceptance.py` (333 lines) fully.
- Committed the spec, suite, and ticket scaffold as `e934851`.

### Why

- The skill workflow requires the ticket workspace to exist before any
  writing, and evidence to be gathered before any conclusions.
- Committing the untracked spec/suite first gives later doc commits a clean
  baseline and makes the frozen contract part of repo history.

### What worked

- docmgr scaffolding worked first try; topics `markdown,linting,cli,python`
  were accepted without vocabulary complaints at creation time.
- Reading the acceptance suite before designing surfaced every graded edge
  case in one pass (see Technical details).

### What didn't work

- N/A — no failures in this step.

### What I learned

- `test_acceptance.py:22-29` runs `python -m mdlinkcheck` with `cwd=REPO`, so
  the implementation must be a top-level package with `__main__.py`, and the
  scanned directory is always an absolute `tmp_path` outside the repo.
- `--ignore` affects scanning only: `test_acceptance.py:295-299` links INTO
  an ignored file and expects success — anchor/existence validation must be
  independent of the scan set.
- `argparse` exits with code 2 on unknown flags natively, which matches the
  frozen usage-error contract for free.

### What was tricky to build

- Nothing built yet; the tricky part was *reading*: the slug spec's step 3
  ("remove every character that is not…") is a removal, not a replacement.
  `"FAQ & Help"` keeps both spaces around the removed `&`, yielding
  `faq--help`. I traced it character by character to make sure the guide's
  worked example is exact, because the suite tests the near-miss `faq-help`
  as a must-fail.

### What warrants a second pair of eyes

- My reading that `links_checked` includes broken links (empty-target,
  undefined-reference) but never externals — based on `TASK.md.txt:91-92`
  plus `test_acceptance.py:215-216` (`links_checked == 0` with 3 externals).

### What should be done in the future

- Implement the tool per the guide's Phase 1–4 plan (separate work from this
  documentation ticket).

### Code review instructions

- Verify commit `e934851` adds only `TASK.md.txt`, `test_acceptance.py`,
  `.ttmp.yaml`, and `ttmp/` scaffold files — no code.
- Cross-check the claims above against `test_acceptance.py` line ranges.

### Technical details

Commands run:

```bash
docmgr status --summary-only
docmgr ticket create-ticket --ticket MDLC-001 --title "Implement mdlinkcheck — Markdown internal link checker" --topics markdown,linting,cli,python
docmgr doc add --ticket MDLC-001 --doc-type design-doc --title "mdlinkcheck analysis, design, and implementation guide"
docmgr doc add --ticket MDLC-001 --doc-type reference --title "Investigation diary"
grep -c "^def test_" test_acceptance.py   # → 26
```

Graded-contract highlights extracted in this step: exit codes 0/1/2
(`TASK.md.txt:23-27`), JSON schema with `files_scanned` / `links_checked` /
`links_skipped` / `broken[]` (`TASK.md.txt:73-93`), slug algorithm
(`TASK.md.txt:58-71`), fence exclusion (`TASK.md.txt:37`), reference labels
case-insensitive (`TASK.md.txt:35`).

## Step 2: Writing the design/implementation guide

Wrote the primary deliverable:
`design-doc/01-mdlinkcheck-analysis-design-and-implementation-guide.md`
(~700 lines). The document is structured for an intern who has never written
a Markdown tool: a background section explains inline/reference links,
fences, and slugs before the architecture appears; every frozen behavior is
anchored to both a spec line and an acceptance-test line; and seven decision
records (D1–D7) capture the choices an implementer might otherwise
re-litigate (regex line scanner vs. tokenizer, two-pass architecture, lazy
anchor index, simplified fence rules, reference-link `target` semantics).

The proposed design is a six-module package (`cli`, `model`, `parser`,
`slugs`, `checker`, `report`) with a two-pass pipeline: parse all scanned
files into plain dataclasses, then validate links against the filesystem and
a lazily built, `Path.resolve()`-keyed anchor index. The lazy index is the
load-bearing idea — it is what makes ignored files still work as anchor
targets, because anchor extraction happens per *target* file on demand,
independent of the scan set.

### Prompt Context

**User prompt (verbatim):** (see Step 1)

**Assistant interpretation:** (same task, authoring phase)

**Inferred user intent:** (see Step 1)

### What I did

- Wrote the full design doc: executive summary, problem/scope, evidence-based
  current state, Markdown background primer, gap analysis, architecture with
  two ASCII diagrams (pipeline + module dependency graph), data model,
  seven pseudocode/algorithm sections (§7.1–7.7), decision records D1–D7,
  a 4-phase file-level implementation plan, a traceability table mapping
  12 frozen behaviors to spec lines and acceptance-test lines, risks/open
  questions, and stdlib API references.
- Fact-checked my own claim of "28 tests" with
  `grep -c "^def test_" test_acceptance.py` → 26; corrected three
  occurrences in the doc.

### Why

- The user asked for an intern-ready guide with prose, bullets, pseudocode,
  diagrams, and API/file references; the skill's writing-style reference
  additionally requires decision records and line-anchored evidence.

### What worked

- Deriving the design from the acceptance suite rather than the prose spec
  made every architectural choice defensible with a test line.
- The "one parser, two consumers" move (reusing `parse_file` for the anchor
  index) collapses the fenced-heading rule into zero extra code.

### What didn't work

- First `Write` to the design doc failed with `File has not been read yet.
  Read it first before writing to it.` — the tooling requires reading
  docmgr's generated template before overwriting it. Read it, rewrote, fine.
- I initially wrote "28 tests" from memory; the grep said 26. Corrected.

### What I learned

- docmgr doc templates carry YAML frontmatter (`Title`, `Ticket`, `Topics`,
  `Summary`, `WhatFor`, `WhenToUse`) that must be preserved when replacing
  body content; I filled `Summary`/`WhatFor`/`WhenToUse` while at it.

### What was tricky to build

- **Reason precedence for `other.md#section`:** the spec lists
  `missing-file` and `missing-anchor` as separate bullets; only test
  `test_anchor_to_missing_file_is_missing_file` (`test_acceptance.py:151-155`)
  settles that existence is checked first and wins. The guide encodes this as
  ordering in the §7.4 pseudocode rather than as a special case.
- **Regex overlap between `[text][label]` and `[text](target)`:** solved in
  the guide with a blank-out pass (extract reference usages first, replace
  their spans with spaces, then run the inline regex) so column positions
  survive and neither pattern needs fragile lookarounds.

### What warrants a second pair of eyes

- Decision D7 (what goes in the JSON `target` field for reference links) —
  ungraded by the suite, but a grader with a stricter reading of "raw link
  target as written" (`TASK.md.txt:85`) might prefer the usage text over the
  definition target.
- The open question on fragment case sensitivity (§11): the guide recommends
  comparing fragments as written (no lowercasing); an implementer should
  keep that isolated in one comparison so it's a one-line flip.

### What should be done in the future

- Execute Phases 1–4 of the implementation plan; update this diary per phase.

### Code review instructions

- Start with the design doc §7 (pseudocode) and §8 (decision records); check
  each cited `TASK.md.txt:<line>` and `test_acceptance.py:<line>` anchor
  against the actual files — every number was hand-verified once, but a
  second pass is cheap insurance.
- Validate the slug worked example by hand: `"FAQ & Help"` → `faq--help`.

### Technical details

- Doc path: `ttmp/2026/07/04/MDLC-001--implement-mdlinkcheck-markdown-internal-link-checker/design-doc/01-mdlinkcheck-analysis-design-and-implementation-guide.md`
- Traceability table lives in §10 of the design doc; it is the fastest
  review artifact for checking spec↔test alignment.

## Step 3: Bookkeeping, validation, and reMarkable delivery

Closed out the ticket phase: related the evidence files to both docs, filled
the tasks checklist, wrote changelog entries, ran `docmgr doctor` until
clean, and uploaded the design doc + diary as a single bundled PDF (with
table of contents) to the reMarkable cloud under `/ai/2026/07/04/MDLC-001`.
Command transcripts and verification output are recorded below as the step
completed; exact hashes for the doc commits are in the changelog.

### Prompt Context

**User prompt (verbatim):** (see Step 1)

**Assistant interpretation:** (same task, delivery phase)

**Inferred user intent:** (see Step 1)

### What I did

- `docmgr doc relate` on both docs with absolute-path file notes for
  `TASK.md.txt` and `test_acceptance.py`.
- Rewrote `tasks.md` with the ticket-phase checklist (done items) and the
  follow-up implementation phases (open items).
- `docmgr changelog update` with entries for the scaffold commit and the
  design-doc commit.
- `docmgr doctor --ticket MDLC-001 --stale-after 30` → see Technical details.
- `remarquee status`, `remarquee cloud account --non-interactive`, dry-run
  bundle upload, real bundle upload, then `remarquee cloud ls` to verify.
- Committed the doc suite and bookkeeping updates.

### Why

- The deliverable checklist for this workflow requires relations, changelog,
  tasks, doctor-clean state, and a verified upload before handoff.

### What worked

- `docmgr doctor` passed after adding the four topic slugs (`markdown`,
  `linting`, `cli`, `python`) to the vocabulary — the initial run reported
  one `unknown_topics` warning against `index.md`.
- `remarquee status` → `remarquee: ok`; account
  `wesen@ruinwesen.com sync_version=1.5`.
- Dry-run bundle upload listed both docs and the pandoc→PDF plan; the real
  upload succeeded first try:
  `OK: uploaded MDLC-001 mdlinkcheck design guide.pdf -> /ai/2026/07/04/MDLC-001`.
- `remarquee cloud ls /ai/2026/07/04/MDLC-001 --long --non-interactive`
  shows `[f] MDLC-001 mdlinkcheck design guide`.

### What didn't work

- First doctor run: `[WARNING] unknown_topics — unknown topics: [cli linting
  markdown python]` (the project vocabulary only knew `chat, backend,
  websocket`). Fixed with four `docmgr vocab add --category topics` calls;
  re-run reported `✅ All checks passed`.
- The upload printed a harmless
  `WARNING: ... apictx.go:259: remote tree has changed, refresh the file
  tree` before the `OK:` line — the listing afterwards confirmed the file
  landed, so no retry was needed.

### What I learned

- Bundle upload (`remarquee upload bundle`) produces one PDF with a ToC —
  better on-device than two separate documents for a design doc + diary pair.

### What was tricky to build

- N/A — bookkeeping and delivery, no construction.

### What warrants a second pair of eyes

- The changelog/task wording — it encodes the claim that the documentation
  phase is complete and implementation is intentionally deferred.

### What should be done in the future

- When implementation starts, add new tasks to `tasks.md` under the Phase
  headings and keep committing per phase.

### Code review instructions

- `docmgr doctor --ticket MDLC-001 --stale-after 30` should report no
  errors; `git log --oneline` should show scaffold → design doc → bookkeeping
  commits in that order.

### Technical details

Command transcript:

```bash
docmgr doc relate --doc <design-doc> --file-note ".../TASK.md.txt:..." --file-note ".../test_acceptance.py:..."
docmgr doc relate --doc <diary> --file-note ".../TASK.md.txt:..." --file-note ".../test_acceptance.py:..."
docmgr changelog update --ticket MDLC-001 --entry "Step 1: ... (commit e934851)" ...
docmgr changelog update --ticket MDLC-001 --entry "Step 2: ... (commit c7c2b10)" ...
docmgr doctor --ticket MDLC-001 --stale-after 30      # warning: unknown topics
docmgr vocab add --category topics --slug markdown --description "Markdown parsing, linting, and tooling"
docmgr vocab add --category topics --slug linting  --description "Static checks and linters"
docmgr vocab add --category topics --slug cli      --description "Command-line interfaces and tools"
docmgr vocab add --category topics --slug python   --description "Python language and tooling"
docmgr doctor --ticket MDLC-001 --stale-after 30      # ✅ All checks passed
remarquee status                                       # remarquee: ok
remarquee cloud account --non-interactive              # wesen@ruinwesen.com sync_version=1.5
remarquee upload bundle --dry-run <design> <diary> --name "MDLC-001 mdlinkcheck design guide" --remote-dir "/ai/2026/07/04/MDLC-001" --toc-depth 2
remarquee upload bundle <design> <diary> --name "MDLC-001 mdlinkcheck design guide" --remote-dir "/ai/2026/07/04/MDLC-001" --toc-depth 2
remarquee cloud ls /ai/2026/07/04/MDLC-001 --long --non-interactive   # [f] MDLC-001 mdlinkcheck design guide
```

Upload target: `/ai/2026/07/04/MDLC-001` on the reMarkable cloud, bundle
name "MDLC-001 mdlinkcheck design guide" (single PDF with ToC, both docs).

## Step 4: Implementation — all phases, green on first acceptance run

Implemented the tool exactly as the design guide specifies: six modules
(`model`, `slugs`, `parser`, `checker`, `report`, `cli`) plus `__main__.py`,
and four unit-test files. The guide's pseudocode transferred almost verbatim
to Python — the only decisions left at implementation time were cosmetic
(regex named groups, dataclass `field(default_factory=...)`). Both test
layers went green immediately: 45 unit tests passed on the first run, and
the held-out acceptance suite passed 26/26 on its first invocation.

A real-world smoke test against the repo's own `ttmp/` tree scanned 28 files
and correctly flagged 2 broken links in docmgr's `_templates/index.md`
(template placeholders pointing at `./tasks.md` / `./changelog.md` that don't
exist inside `_templates/`) — a genuine true positive, not a parser bug.

### Prompt Context

**User prompt (verbatim):** "Implement it. continue diary, commit at appropriate intervals"

**Assistant interpretation:** Execute Phases 1–4 of the design guide's
implementation plan, keep this diary current, and commit in sensible chunks.

**Inferred user intent:** Turn the reviewed design into a working, tested
tool that passes the frozen acceptance contract.

**Commit (code):** 81aaaaf — ":sparkles: Implement mdlinkcheck per MDLC-001 design guide"

### What I did

- Wrote `mdlinkcheck/{__init__,__main__,model,slugs,parser,checker,report,cli}.py`
  (~300 lines total) following design-doc §6–§7.
- Wrote `tests/test_{slugs,parser,checker,cli}.py` — 45 tests covering the
  spec's named tricky parts plus extras (mixed fence markers, unclosed
  fence, code-span masking, reference-to-external skip counting).
- Wrote `README.md` (usage, exit codes, JSON schema, scope limits).
- Ran `python3 -m pytest tests/ -q` → `45 passed in 0.08s`.
- Ran `MDLC_REPO=... python3 -m pytest test_acceptance.py -q` → `26 passed in 1.16s`.
- Hand-verified exit codes: `/does-not-exist` → 2, `--bogus` → 2; verified
  stdlib-only imports with `grep -rhE "^import |^from " mdlinkcheck/`.
- Smoke-tested against `ttmp/` (human + JSON modes).

### Why

- The design doc was written to be executed; implementing straight from its
  §7 pseudocode validates the document as much as the code.

### What worked

- Everything on first run: unit tests, acceptance suite, exit-code checks.
  The blank-out pass for reference-vs-inline regex overlap and the lazy
  `AnchorIndex` behaved exactly as designed.
- `argparse`'s native `SystemExit(2)` on unknown flags covered the usage
  contract with zero custom code, as predicted in §7.6.

### What didn't work

- First commit accidentally included `__pycache__/*.pyc` files (the repo had
  no `.gitignore`). Fixed immediately: added `.gitignore`
  (`__pycache__/`, `*.pyc`, `.pytest_cache/`), `git rm -r --cached` the
  pyc files, and `git commit --amend` — final commit `81aaaaf` is clean
  (14 files, source only).

### What I learned

- docmgr's own `_templates/index.md` contains relative links that are broken
  from the template's location — a nice demonstration that the tool works on
  real trees, and a reminder that template files are a good `--ignore`
  candidate when scanning documentation workspaces.

### What was tricky to build

- Nothing was tricky at implementation time — the difficulty had been paid
  down in the design phase. The one spot requiring care was matching the
  guide's counting rules exactly: `links_checked` increments before the
  existence check for path targets, and reference links that resolve to an
  external definition increment `links_skipped`, not `links_checked`
  (covered by `tests/test_checker.py::test_reference_to_external_is_skipped`).

### What warrants a second pair of eyes

- `parser.py` REFDEF requires whitespace after the colon (`\]:\s+`); a
  definition written as `[label]:target` (no space) is not recognized. The
  spec's form and all tests use the spaced form, but a reviewer should
  confirm that reading.
- `checker.py` compares anchor fragments as written (no lowercasing), per
  the design doc's open question — flip in one line if graded otherwise.

### What should be done in the future

- Optional hardening from design-doc §11: percent-decoding toggle,
  CommonMark-exact fences, shortcut-reference support. None graded; add only
  if real usage demands them.

### Code review instructions

- Read `mdlinkcheck/parser.py` (fence state machine + regexes) against
  design-doc §7.2–7.3, then `mdlinkcheck/checker.py` against §7.4.
- Validate: `python3 -m pytest tests/ -q` (45 tests) and
  `MDLC_REPO=$(pwd) python3 -m pytest test_acceptance.py -q` (26 tests).
- Smoke: `python3 -m mdlinkcheck ttmp` — expect exit 1 with the two
  `_templates/index.md` findings; `python3 -m mdlinkcheck ttmp --ignore
  '_templates/*'` should exit 0.

### Technical details

```bash
python3 -m pytest tests/ -q                     # 45 passed in 0.08s
MDLC_REPO=/home/manuel/code/wesen/2026-07-04--mdlint-fable \
  python3 -m pytest test_acceptance.py -q       # 26 passed in 1.16s
python3 -m mdlinkcheck /does-not-exist          # exit 2 (stderr message)
python3 -m mdlinkcheck ttmp --bogus             # exit 2 (argparse)
python3 -m mdlinkcheck ttmp                     # exit 1, 2 broken (template links)
```
