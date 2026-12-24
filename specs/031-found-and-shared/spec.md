# Feature Specification: Easier to Find, Better When Shared

**Feature Branch**: `031-found-and-shared`

**Created**: 2026-12-24

**Status**: Implemented — PR #57

## Problem

- `robots.txt` does not say where the sitemap is, so a search engine that was never told about it by
  hand has to find each painting by following links.
- A shared link names its painting but not how to show it. Services that read `twitter:card` fall
  back to a small thumbnail.
- Browsers and feed readers ask for `/favicon.ico` and get a 404.

## Requirements

- **FR-001**: `robots.txt` names the sitemap at the site's own address and blocks nothing.
- **FR-002**: Every page that has a picture asks for the large link preview.
- **FR-003**: `/favicon.ico` exists, made from the icon the site already uses.

## Success Criteria

- **SC-001**: The build fails if any of the three is missing or wrong.
- **SC-002**: No page looks different.

## Out of scope

The home page describes itself as "Online Gallery" in search results. Better words should come from
the artist, so the question is in `docs/artist-requests.md`.
