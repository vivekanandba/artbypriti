# Implementation Plan: Checks That Could Not Fail

**Spec**: [spec.md](./spec.md) · **Branch**: `026-gates-that-cannot-fail` · **Created**: 2026-12-24

## Approach

- The new checks read tags with the standard library's `HTMLParser`. The minifier drops attribute
  quotes when it can, and incident #20 was a pattern that knew only one spelling.
- Expected directive values are written out rather than derived from the template: a check that reads
  its expectation from the thing it guards agrees with any change to it.
- `disableKinds = ["taxonomy"]` removes only the index. Category pages are the `term` kind.
- The worker's cache write moves inside `if (response.ok)`.

## What is left alone, and why

About is `private`, so it is `noindex` and absent from the sitemap. That is the site's own setting
and the two agree, so the check accepts it and only reports a page that is `noindex` **and** listed.

## Verification

Seventeen mutations of the real build, each reporting how many places it changed; unit tests per
check; the worker test run against both the old and the new worker.
