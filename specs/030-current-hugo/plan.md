# Implementation Plan: A Current Hugo, Without a Sass Compiler

**Spec**: [spec.md](./spec.md) · **Branch**: `030-current-hugo` · **Created**: 2026-12-24

## Approach

- The theme's `.scss` files are plain nested CSS. `assets/css/main.css` imports them and Hugo's own
  `css.Build` bundles them, so no Sass binary is needed.
- The bundle targets browsers that predate CSS nesting, so older phones still get the styles.
- `LanguageCode` becomes `Locale` in four theme templates. They are edited in place and recorded in
  `themes/gallery/UPSTREAM.md`; overriding four files to change one word each would cost more.
- Hugo's "extended" download is now the same file as the plain one, so `make` fetches the plain one.

## Verification

The two builds are compared: every page and feed, the stylesheet rule by rule, and every image pixel
by pixel. Then the full browser suite runs against the committed screenshots.

Nine screenshots differed. Every changed pixel was inside a painting: Hugo's newer JPEG encoder
rounds differently. The largest change was 18 levels out of 255, on a few dozen pixels per page.
Text, layout and background were identical, so all baselines were re-recorded.
