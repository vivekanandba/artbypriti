# Implementation Plan: The Live Site Is Checked After Every Deploy

**Spec**: [spec.md](./spec.md) · **Branch**: `027-live-after-deploy` · **Created**: 2026-12-24

## Approach

- The service worker's cache is already named after the commit in CI, so `sw.js` says which build is
  live. No new marker is needed.
- `check-live.py --build ID --wait SECONDS` repeats the whole check until it is clean or time is up,
  and reports only the last round. Pages are cached for ten minutes, so the deploy waits twelve.
- The expected policy is written out in both scripts, with a test that the two agree.

## Verification

Unit tests drive the switchover with a fake clock and serve the real `assets/sw.js`. The first
version of the check read an old cache name out of that file's comments and called it live; only the
run against the real site showed it, so the test now uses the real file.
