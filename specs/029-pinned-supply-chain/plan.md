# Implementation Plan: Everything CI Runs Is Pinned and Checked

**Spec**: [spec.md](./spec.md) · **Branch**: `029-pinned-supply-chain` · **Created**: 2026-12-24

## Approach

- `.hugo-version` holds the version and checksum. `make` downloads that release into `.tools/`
  through `scripts/fetch-release.sh`, which refuses a mismatch. The workflows call `make` and no
  longer install Hugo. The Hugo installed on the development machine is shared with another project
  and is left alone.
- gitleaks goes through the same script, as `make secret-scan`.
- The image cache is keyed on `.hugo-version`, so an upgrade starts a fresh cache.
- `make build-strict` is the one strict build; `make check` and the pre-push hook each had a copy.
- Dependabot covers actions, npm and pip. Its commits start with `No-Spec:`, the recorded reason the
  intent gate already accepts, because it cannot write a spec.
- `make clean` ended by running Hugo, which built the site it had just deleted. It no longer does.

## Verification

Each pinning test is run against a deliberately loosened workflow. The built site is compared with
the previous build.
