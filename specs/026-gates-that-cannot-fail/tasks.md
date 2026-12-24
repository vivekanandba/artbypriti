# Tasks: Checks That Could Not Fail

**Spec**: [spec.md](./spec.md) · **Plan**: [plan.md](./plan.md) · **Branch**: `026-gates-that-cannot-fail`

- [x] **T001** Planted each defect in a copy of the build and recorded which the gate missed.
- [x] **T002** Added the page, painting, link-preview and findability checks, and `srcset` targets.
- [x] **T003** Seventeen mutations of the real build, all red; the unmodified build green.
- [x] **T004** `tests/unit/test_page_completeness.py`; the "clean site" fixture became a complete one.
- [x] **T005** Removed the `/categories/` index; all ten category pages still build and are linked.
- [x] **T006** The worker stores only successful responses, with a browser test.
- [x] **T007** `make visual-update` rewrites every baseline (`CON-VER-010`), not only those that
  exceed the tolerance.
