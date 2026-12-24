# Local development helpers. Hugo is downloaded on first use, at the version in .hugo-version.
# Visual regression additionally requires Docker. Run `make` for the list.

.DEFAULT_GOAL := help
.PHONY: help setup serve build check check-all test coverage preflight live spec-required visual visual-built visual-update build-strict hugo-path secret-scan constitution-ids lint new clean

# Pinned so screenshots are comparable: the container fixes font rendering, which is the
# only way CI and a developer machine agree (spec FR-006). Must match the @playwright/test
# version in package.json.
PLAYWRIGHT_IMAGE := mcr.microsoft.com/playwright:v1.62.1-noble

# Neither linter is installed on this machine, and neither is guaranteed on the runner, so
# both are pinned and run in a container / an ephemeral env (CON-VER-004: run the check where
# it will actually run, and make "where" the same everywhere).
SHELLCHECK_IMAGE := koalaman/shellcheck:v0.10.0
BANDIT_VERSION   := 1.9.2
BANDIT_IMAGE     := python:3.12-slim
# This repo's own shell, by glob so a new script is linted without anyone remembering to add it.
# .githooks/* are deliberately NOT here (CON-COV-004): their header block is vendored house-gates
# (v1.7.x), linted once in the fleet repo that generates it. Style-linting a vendored artifact in
# the host turns the next re-vendoring into a red build nobody here can fix -- the incident that
# rule records. The project's own hook logic lives in scripts/check-local-gates.sh, linted below.
SHELL_FILES      := $(wildcard scripts/*.sh)
DOCKER_RUN = docker run --rm -v "$(CURDIR):/work" -w /work \
	--user "$(shell id -u):$(shell id -g)" \
	-e HOME=/tmp -e npm_config_cache=/tmp/.npm -e CI \
	$(PLAYWRIGHT_IMAGE)

# .hugo-version holds the version and the SHA-256 of its Linux archive, from the release's own
# checksums file. The binary goes in .tools/, so every branch, every project on this machine and
# CI can each be on their own version. On another platform: make build HUGO=hugo
HUGO_VERSION := $(word 1,$(shell cat .hugo-version))
HUGO_SHA256  := $(word 2,$(shell cat .hugo-version))
HUGO_BIN     := .tools/hugo-$(HUGO_VERSION)
HUGO         ?= $(HUGO_BIN)
HUGO_URL     := https://github.com/gohugoio/hugo/releases/download/v$(HUGO_VERSION)/hugo_extended_$(HUGO_VERSION)_linux-amd64.tar.gz
# Only our own copy is something make can fetch; HUGO=hugo is found on PATH.
HUGO_DEP     := $(filter $(HUGO_BIN),$(HUGO))

GITLEAKS_VERSION := 8.21.2
GITLEAKS_SHA256  := 5bc41815076e6ed6ef8fbecc9d9b75bcae31f39029ceb55da08086315316e3ba
GITLEAKS         := .tools/gitleaks-$(GITLEAKS_VERSION)
GITLEAKS_URL     := https://github.com/gitleaks/gitleaks/releases/download/v$(GITLEAKS_VERSION)/gitleaks_$(GITLEAKS_VERSION)_linux_x64.tar.gz

# --cleanDestinationDir matters: without it Hugo leaves stale files in public/ (a renamed
# stylesheet keeps its predecessor), which makes output assertions report phantom problems.
#
# This is the ONLY way the site is built, by tests and by the deploy alike (CON-COV-005: when
# two code paths build the same artifact, test the one that ships). The deploy used to run its
# own `hugo --minify --baseURL ...`, so every browser test exercised a build that never shipped.
# BASE_URL is the one input the deploy supplies; empty means hugo.toml's.
BASE_URL ?=
HUGO_BUILD = $(HUGO) --minify --gc --cleanDestinationDir $(if $(BASE_URL),--baseURL "$(BASE_URL)",)

# The shared constitution lives in another repository. CI only gets THIS one, so the rule IDs
# are vendored (docs/constitution-ids.txt) and refreshed from the mirror on purpose, never read
# live by a gate (CON-VER-004).
MIRROR := $(HOME)/data-dash/.constitution-mirror/CONSTITUTION.md

help: ## Show this help
	@grep -E '^[a-z-]+:.*?## .*$$' $(MAKEFILE_LIST) \
	  | awk 'BEGIN{FS=":.*?## "}{printf "  \033[1m%-14s\033[0m %s\n", $$1, $$2}'

setup: ## Install the git hooks (run once per clone)
	@git config core.hooksPath .githooks
	@chmod +x .githooks/* scripts/*.sh 2>/dev/null || true
	@echo "core.hooksPath = $$(git config core.hooksPath)"
	@echo "pre-commit: secrets, protected branch, spec hygiene   (0.13s)"
	@echo "commit-msg: does the message say why"
	@echo "pre-push:   everything CI runs (make preflight)"
	@echo "Bypass any with --no-verify when you want CI to be the judge."

live: ## Check the DEPLOYED site (what the scheduled Health workflow runs)
	python3 scripts/check-live.py

preflight: ## Everything CI checks, run locally (what pre-push runs)
	scripts/preflight.sh

$(HUGO_BIN):
	scripts/fetch-release.sh $(HUGO_URL) $(HUGO_SHA256) hugo $@

$(GITLEAKS):
	scripts/fetch-release.sh $(GITLEAKS_URL) $(GITLEAKS_SHA256) gitleaks $@

hugo-path: | $(HUGO_DEP) ## Print the path of the pinned Hugo
	@echo $(HUGO)

serve: | $(HUGO_DEP) ## Dev server with drafts at http://localhost:1313
	$(HUGO) server -D

build: | $(HUGO_DEP) ## Production build into ./public
	$(HUGO_BUILD)

build-strict: | $(HUGO_DEP) ## The same build with every warning an error (what the gates run)
	$(HUGO_BUILD) --panicOnWarning --printPathWarnings

# The gates are what everything else trusts, and they have shipped five bugs of their own.
# Testing them is not optional ceremony; COVERAGE_FLOOR only ever ratchets up (CON-COV-002).
COVERAGE_FLOOR ?= 95

test: ## Unit-test the gate scripts
	python3 -m coverage run -m pytest
	@python3 -m coverage report --fail-under=$(COVERAGE_FLOOR)

coverage: ## Unit tests with a line-by-line miss report
	python3 -m coverage run -m pytest
	python3 -m coverage report -m

check: test ## Everything fast: unit tests, specs, front matter, strict build, output assertions
	python3 scripts/check-specs.py
	python3 scripts/check-citations.py
	python3 scripts/check-content.py
	$(MAKE) build-strict
	python3 scripts/check-output.py public
	python3 scripts/check-shipped-deps.py public

lint: ## Static analysis of the gates' own code: shellcheck + bandit (needs Docker and uv)
	docker run --rm -v "$(CURDIR):/mnt" --user "$(shell id -u):$(shell id -g)" \
	  $(SHELLCHECK_IMAGE) --severity=style $(SHELL_FILES)
	@echo "shellcheck: clean"
	docker run --rm -v "$(CURDIR):/work" -w /work --user "$(shell id -u):$(shell id -g)" \
	  -e HOME=/tmp $(BANDIT_IMAGE) bash -c \
	  'pip install --quiet --no-warn-script-location bandit==$(BANDIT_VERSION) && \
	   python -m bandit -r scripts/ -ll -q'
	@echo "bandit (medium+): clean"

secret-scan: | $(GITLEAKS) ## Look for secrets in the whole git history
	$(GITLEAKS) detect --source . --no-banner --redact --exit-code 1

constitution-ids: ## Refresh docs/constitution-ids.txt from the local constitution mirror
	@test -f $(MIRROR) || { \
	  echo "No constitution mirror at $(MIRROR)."; \
	  echo "It is created by the fleet repo's tools/install.sh; nothing else can supply it."; \
	  exit 1; }
	@python3 scripts/refresh-constitution-ids.py
	@echo "Review the diff before committing — this file is what CI checks citations against."

spec-required: ## Check this branch records intent (spec or No-Spec:). BASE=main by default
	python3 scripts/check-specs.py --diff-base $(or $(BASE),main)

check-all: check lint visual ## Every gate, including visual regression (needs Docker)

visual: build ## Visual regression against committed baselines (needs Docker)
	$(MAKE) visual-built

visual-built: ## Browser suite against the ALREADY-BUILT public/ — what the deploy runs on its artifact
	$(DOCKER_RUN) bash -c 'npm ci --no-audit --no-fund >/dev/null && npx playwright test'

visual-update: build ## Re-record baselines after an INTENTIONAL design change
	$(DOCKER_RUN) bash -c 'npm ci --no-audit --no-fund >/dev/null && npx playwright test --update-snapshots=all'
	@echo
	@echo "Baselines re-recorded. Review the changed PNGs before committing —"
	@echo "they are the record of how the site is supposed to look."

new: | $(HUGO_DEP) ## Scaffold an artwork: make new SLUG=my-painting
	@test -n "$(SLUG)" || { echo "usage: make new SLUG=my-painting"; exit 1; }
	$(HUGO) new content/$(SLUG)/index.md
	@echo
	@echo "Next: put the image in content/$(SLUG)/ (named $(SLUG).jpg, or update"
	@echo "the 'resources' src), fill in description/dimensions, set draft: false."

clean: ## Remove build output, test artifacts, and the local image-variant cache
	rm -rf public public-check resources/_gen test-results playwright-report
