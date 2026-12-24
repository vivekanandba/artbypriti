# Feature Specification: Everything CI Runs Is Pinned and Checked

**Feature Branch**: `029-pinned-supply-chain`

**Created**: 2026-12-24

**Status**: Implemented — PR #50

## Problem

The deploy job can publish the site, and it ran code nobody had pinned. The GitHub Actions were
named by tag, which their owner can move. Hugo and gitleaks were downloaded and run without checking
what arrived; Hugo was installed as root. `pip-audit`, which audits everything else, was whatever
version was newest that day.

Nothing proposed updates either, so what was pinned only got older. The Hugo version was written in
three workflows, and a developer built with whichever Hugo their machine had. Every pull request
ran the unit tests twice.

## Requirements

- **FR-001**: Every action is pinned to a commit.
- **FR-002**: A downloaded binary runs only if its SHA-256 is the one recorded in this repository.
- **FR-003**: Every Python tool CI installs is pinned to an exact version.
- **FR-004**: The Hugo version is written once, and CI and a developer build with the same binary.
- **FR-005**: Updates are proposed automatically, at least two weeks after release.
- **FR-006**: The unit tests run once per pull request.

## Success Criteria

- **SC-001**: A tag instead of a commit, a download in a workflow, or an unpinned install fails the
  unit tests.
- **SC-002**: An archive with any other checksum is refused and nothing is installed.
- **SC-003**: The built site is unchanged.

## Out of scope

Container images are named by version, not by digest. Upgrading Hugo is the next change.
