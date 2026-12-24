# Feature Specification: Paintings Appear Sooner, and Without JavaScript

**Feature Branch**: `028-paintings-sooner`

**Created**: 2026-12-24

**Status**: Implemented — PR #49

## Problem

Every painting waited for a script. The HTML carried `data-src`, which a browser ignores, and
lazysizes copied it to `src` after it had loaded. On an artwork page the painting is what the visitor
came for, and it was the last thing requested. When it arrived the page moved, and a visitor without
JavaScript saw no paintings at all.

## Requirements

- **FR-001**: An artwork page names its painting in the HTML and asks for it at high priority.
- **FR-002**: The artwork page does not move when the painting arrives.
- **FR-003**: Without JavaScript, artwork pages and the home page show their paintings.
- **FR-004**: The site looks the same: no baseline changes.
- **FR-005**: The home page does not get slower.

## Success Criteria

- **SC-001**: On a throttled phone the painting on `/ganesha-with-lines/` and `/pear/` appears
  sooner than before, with no layout shift.
- **SC-002**: The build fails if an artwork image goes back to waiting for a script.
