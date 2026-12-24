# Feature Specification: The Live Site Is Checked After Every Deploy

**Feature Branch**: `027-live-after-deploy`

**Created**: 2026-12-24

**Status**: Implemented — PR #48

## Problem

A deploy ended when GitHub Pages accepted the files. Nothing then asked whether visitors were being
served them: the live check ran only on Mondays, so a bad deploy could stand for a week. Run by hand
just after one deploy it reported an error that was gone a minute later, so it could not simply be
added to the job either.

The check was also too forgiving. A loosened Content-Security-Policy was a warning, which nobody is
told about. Its `script-src` test looked for `script-src 'self'` as text, and
`script-src 'self' 'unsafe-inline'` contains it.

## Requirements

- **FR-001**: Every deploy ends by confirming the live site is the build it just published.
- **FR-002**: The check retries while a new version takes over, and fails if it never does.
- **FR-003**: Any difference between the live policy and the shipped one is an error, compared
  value by value.
- **FR-004**: "Could not tell" is reported as that, never as "not published" (`CON-VER-005`).
- **FR-005**: When the pre-push hook blocks on the browser suite, it says which tests failed.

## Success Criteria

- **SC-001**: Against the live site, the check passes for the deployed build and fails for any other.
- **SC-002**: The deploy of this change runs the check and it passes.
