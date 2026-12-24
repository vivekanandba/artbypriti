# Tasks: The Live Site Is Checked After Every Deploy

**Spec**: [spec.md](./spec.md) · **Plan**: [plan.md](./plan.md) · **Branch**: `027-live-after-deploy`

- [x] **T001** `check-live.py`: exact policy comparison, `--build`, `--wait`, and "could not tell".
- [x] **T002** Unit tests, including the switchover and a build that never arrives.
- [x] **T003** The deploy job runs the check; `test_toolchain_pins.py` fails if it stops doing so.
- [x] **T004** The pre-push hook prints the failing browser tests.
- [x] **T005** Watch the check pass at the end of this change's own deploy (run 51651253622).
