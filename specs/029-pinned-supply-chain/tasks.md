# Tasks: Everything CI Runs Is Pinned and Checked

**Input**: [spec.md](./spec.md), [plan.md](./plan.md)

- [x] **T001** `scripts/fetch-release.sh` and tests for the accept and the refusal.
- [x] **T002** `.hugo-version`; `make`, the pre-push hook and the workflows build with it.
- [x] **T003** `make secret-scan`; `requirements-audit.txt`; actions pinned to commits.
- [x] **T004** Dependabot, able to pass the intent gate.
- [x] **T005** Unit tests run once per pull request.
- [x] **T006** Loosen each pin in turn and watch the tests fail; compare the built site.
