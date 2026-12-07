SHELL := /bin/bash
.DEFAULT_GOAL := help

DEV_IMAGE := psyb0t/market-range-forecaster-dev
PROD_IMAGE := psyb0t/market-range-forecaster
MIN_TEST_COVERAGE := 90
TAG = $(shell awk -F\" '/^version *= */ {print "v" $$2; exit}' pyproject.toml)
UID := $(shell id -u)
GID := $(shell id -g)
DOCKER_SOCK := /var/run/docker.sock
DOCKER_GID := $(shell stat -c '%g' $(DOCKER_SOCK) 2>/dev/null || echo 0)

# test-image: a local model directory to use instead of downloading the published model (optional).
MODEL_FROM ?=

DEV_RUN := docker run --rm --init --user $(UID):$(GID) -e HOME=/tmp \
	-v $(CURDIR):/work -w /work $(DEV_IMAGE)
DEV_RUN_DIND := docker run --rm --init --user $(UID):$(GID) \
	--group-add $(DOCKER_GID) -e HOME=/tmp -e PYTHONPATH=$(CURDIR)/src \
	-v $(CURDIR):$(CURDIR) -w $(CURDIR) \
	-v $(DOCKER_SOCK):$(DOCKER_SOCK) $(DEV_IMAGE)

.PHONY: help dev-image shell dep format lint lint-fix sec test test-unit test-image test-coverage build run version clean \
	docs-lock docs-build

help: ## List supported operations
	@awk 'BEGIN {FS = ":.*## "}; /^[a-zA-Z0-9_.-]+:.*## / {printf "%-22s %s\n", $$1, $$2}' $(MAKEFILE_LIST)

dev-image: ## Build the locked development environment
	docker build -f Dockerfile.dev -t $(DEV_IMAGE) .

shell: dev-image ## Open an interactive development shell
	docker run --rm -it --init --user $(UID):$(GID) -e HOME=/tmp -v $(CURDIR):/work -w /work $(DEV_IMAGE) bash

dep: dev-image ## Refresh uv.lock from pyproject.toml (keeps the exclude-newer age gate)
	$(DEV_RUN) bash -ceu 'uv lock'

format: dev-image ## Format source
	$(DEV_RUN) bash -ceu 'ruff format . && ruff check --select I --fix .'

lint: dev-image ## Run all static checks
	$(DEV_RUN) bash -ceu 'ruff format --check . && ruff check . && mypy'

lint-fix: format ## Apply safe formatter fixes
	@$(MAKE) lint

sec: dev-image ## Security scan of the source (writes sec.sarif)
	$(DEV_RUN) bash -ceu 'bandit -q -r src -f sarif -o sec.sarif'

test: test-unit ## Run the normal complete test suite

test-unit: dev-image ## Run the unit suite
	$(DEV_RUN) bash -ceu 'pytest -q'

test-coverage: dev-image ## Enforce the coverage threshold (writes coverage-percent.txt)
	$(DEV_RUN) bash -ceu 'pytest -q --cov --cov-report=term --cov-report=json:/tmp/coverage.json \
		--cov-fail-under=$(MIN_TEST_COVERAGE) && python -c "import json; \
		print(round(json.load(open(\"/tmp/coverage.json\"))[\"totals\"][\"percent_covered\"], 1))" > coverage-percent.txt'

build: ## Build the production image (code only; the model is downloaded at first use)
	docker build -t $(PROD_IMAGE):$(TAG) -t $(PROD_IMAGE):latest .

test-image: build dev-image ## Run the built image: check, and predict on synthetic bars (MODEL_FROM=dir to skip the download)
	docker run --rm --init --user $(UID):$(GID) --group-add $(DOCKER_GID) -e HOME=/tmp -e PYTHONPATH=$(CURDIR)/src \
		-v $(CURDIR):$(CURDIR) -w $(CURDIR) -v $(DOCKER_SOCK):$(DOCKER_SOCK) \
		$(if $(MODEL_FROM),-v $(abspath $(MODEL_FROM)):$(abspath $(MODEL_FROM)):ro) $(DEV_IMAGE) \
		bash -ceu 'python tests/image_smoke.py $(PROD_IMAGE):$(TAG) $(if $(MODEL_FROM),$(abspath $(MODEL_FROM)))'

run: build ## Show the image's command-line help
	docker run --rm --init $(PROD_IMAGE):latest --help

PAGES_NODE_IMAGE := node:24.21.0-bookworm-slim@sha256:d6aa754f16b3197301076f047b5def2f02ea1dbbc2ca920407d46d7ec7f87b20
DOCS_RUN := docker run --rm --cap-drop ALL --security-opt no-new-privileges \
	--user "$$(id -u):$$(id -g)" -e HOME=/tmp -e COREPACK_HOME=/work/website/.corepack \
	-v "$(CURDIR):/work:ro" -v "$(CURDIR)/website:/work/website" -w /work/website

docs-lock: ## Refresh website/pnpm-lock.yaml (keeps the minimumReleaseAge gate)
	$(DOCS_RUN) $(PAGES_NODE_IMAGE) corepack pnpm install --lockfile-only --ignore-scripts --store-dir .pnpm-store

docs-build: ## Build the documentation site into website/build
	$(DOCS_RUN) $(PAGES_NODE_IMAGE) corepack pnpm install --frozen-lockfile --ignore-scripts --store-dir .pnpm-store
	$(DOCS_RUN) --network none $(PAGES_NODE_IMAGE) corepack pnpm run build

version: ## Print the canonical version
	@echo $(TAG)

clean: ## Remove only project-owned build artifacts
	rm -rf model coverage-percent.txt sec.sarif .pytest_cache .ruff_cache website/build website/.docusaurus
	docker image rm $(DEV_IMAGE) 2>/dev/null || true
