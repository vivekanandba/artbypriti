# Implementation Plan: Paintings Appear Sooner, and Without JavaScript

**Spec**: [spec.md](./spec.md) · **Branch**: `028-paintings-sooner` · **Created**: 2026-12-24

## Approach

- Artwork pages use plain `src`, `srcset` and `sizes` with `fetchpriority="high"`.
- Home and category cards stay on lazysizes and gain a `<noscript>` copy of the image.
  `@media (scripting: none)` hides the one that cannot load.
- The artwork image loses its CSS `width: 100%`. Its figure shrink-wraps, so that was a percentage of
  nothing until the image arrived, and the caption jumped down when it did.

## Why the cards were left alone

On a prototype, native loading made the home page's painting later (2680 → 3324 ms): the browser
fetches several cards at once and they compete with the first.

## Measured on the shipped build

390 px at 3x, 1.6 Mbps, 4x CPU slowdown, gzip as on GitHub Pages, median of seven:

| Page | Before | After | Layout shift |
| --- | --- | --- | --- |
| `/ganesha-with-lines/` | 1992 ms | 1396 ms | 0.115 → 0 |
| `/pear/` | 2788 ms | 2084 ms | 0.070 → 0 |
| `/` | 2284 ms | 2276 ms | 0 → 0 |

The prototype had also reported no shift, because it was served without gzip and the text painted
late enough to hide it. The browser test withholds the image instead of racing it.

## Limits

A browser too old for the `scripting` media query (Chrome before 120) and with JavaScript off shows
a blank space above each card's image. The painting still appears.
