# Implementation Plan: Easier to Find, Better When Shared

**Spec**: [spec.md](./spec.md) · **Branch**: `031-found-and-shared` · **Created**: 2026-12-24

## Approach

- `layouts/robots.txt` replaces Hugo's built-in one.
- One tag in `layouts/partials/head.html`. Titles, descriptions and pictures are already there as
  Open Graph tags, which the same services read.
- `static/favicon.ico` holds 16, 32 and 48 px versions of `static/images/icon-512.png`.

## Verification

Each new assertion is run against a build with that one thing broken. The browser suite confirms that
nothing visible moved.
