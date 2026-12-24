# Feature Specification: Checks That Could Not Fail

**Feature Branch**: `026-gates-that-cannot-fail`

**Created**: 2026-12-24

**Status**: Implemented — PR #47

## Problem

Eleven defects were planted, one at a time, in a copy of the built site. `check-output.py` passed
every one: the Content-Security-Policy deleted from all 60 pages, a missing image variant, no alt
text anywhere, `noindex` on every page, no `CNAME`. Its CSP checks only examined pages that already
declared a strict policy, so deleting the policy left nothing to examine.

Two real defects had been passing unseen for the same reason: `/categories/` was an empty page
listed in the sitemap, and the service worker stored 404 responses and would replay them offline.

## Requirements

- **FR-001**: Every built page is non-empty and declares exactly one policy whose `default-src`,
  `script-src`, `style-src`, `object-src` and `base-uri` equal the shipped values.
- **FR-002**: Every built page has a canonical link and a non-empty description.
- **FR-003**: Every painting image has non-empty alt text.
- **FR-004**: The home page and every artwork page name one `og:image` that is in the build.
- **FR-005**: The sitemap lists the home page and every artwork, and nothing that was not built; no
  listed page is `noindex`; `CNAME` matches the home page's canonical host.
- **FR-006**: Every `srcset` and `data-srcset` candidate is in the build.
- **FR-007**: `/categories/` is not built. Each category's own page still is.
- **FR-008**: The service worker stores only successful responses.

## Success Criteria

- **SC-001**: Each planted defect turns `check-output.py` red, shown with the mutation applied.
- **SC-002**: The shipped site passes, with 60 pages and 139 paintings examined.
- **SC-003**: A browser that visits a missing page stores nothing for it, and the test is red
  against the previous worker.
