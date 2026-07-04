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

## Implementation phase (follow-up, per design doc §9)

- [ ] Phase 1: package skeleton (`mdlinkcheck/__init__.py`, `__main__.py`, `cli.py`, `report.py` stub) — exit codes 0/2 verified by hand
- [ ] Phase 2: `model.py`, `slugs.py` + `tests/test_slugs.py`, `parser.py` + `tests/test_parser.py`
- [ ] Phase 3: `checker.py` (AnchorIndex) + `tests/test_checker.py`; wire `run_scan`
- [ ] Phase 4: run held-out suite (`MDLC_REPO=... python -m pytest test_acceptance.py -v`), write `README.md`, full green `python -m pytest`
