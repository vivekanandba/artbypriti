# Feature Specification: A Current Hugo, Without a Sass Compiler

**Feature Branch**: `030-current-hugo`

**Created**: 2026-12-24

**Status**: Implemented — PR #56

## Problem

The site was built with Hugo 0.147.8, from June 2025. Hugo 0.170 removed its built-in Sass compiler,
which this site's stylesheet went through, so every release since then fails to build it. Four
settings and template calls the site uses are also deprecated and will be removed.

Left alone, the upgrade only gets harder, and it would come due on the day a fix is needed.

## Requirements

- **FR-001**: The site builds with Hugo 0.171.2 with every warning treated as an error.
- **FR-002**: The build needs no tool other than Hugo.
- **FR-003**: Pages look the same, and their markup is unchanged apart from the stylesheet's name.
- **FR-004**: Paintings are encoded at the same quality setting, with no visible change.

## Success Criteria

- **SC-001**: `make check` passes. Screenshots differ from the old baselines only inside paintings,
  by amounts nobody can see, and are then re-recorded.
- **SC-002**: The two builds are compared file by file and every difference is explained.

## Out of scope

Hugo 0.173 is days old. Updates wait two weeks (spec 029).
