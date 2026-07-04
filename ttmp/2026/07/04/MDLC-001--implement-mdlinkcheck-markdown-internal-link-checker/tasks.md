# Tasks

## Documentation phase (this ticket's deliverable)

- [x] Create MDLC-001 ticket workspace (design doc + diary)
- [x] Read `TASK.md.txt` and `test_acceptance.py` end to end; extract frozen contract
- [x] Write intern-oriented analysis/design/implementation guide (design-doc/01)
- [x] Keep investigation diary (reference/01)
- [x] Relate evidence files to docs
- [x] Update changelog
- [x] Run `docmgr doctor` clean
- [x] Upload design doc + diary bundle to reMarkable (`/ai/2026/07/04/MDLC-001`)
- [x] Commit at intervals (scaffold → docs → bookkeeping)

## Implementation phase (per design doc §9) — done, commit 81aaaaf

- [x] Phase 1: package skeleton (`mdlinkcheck/__init__.py`, `__main__.py`, `cli.py`, `report.py`) — exit codes 0/2 verified by hand
- [x] Phase 2: `model.py`, `slugs.py` + `tests/test_slugs.py`, `parser.py` + `tests/test_parser.py`
- [x] Phase 3: `checker.py` (AnchorIndex) + `tests/test_checker.py`; wire `run_scan`
- [x] Phase 4: held-out suite green (26/26), `README.md` written, unit tests green (45/45)
- [x] Smoke test on real tree (`ttmp/`): 28 files scanned, 2 true-positive broken template links found
