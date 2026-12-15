# Petra Makefile. POSIX shell; on Windows run it from Git Bash.
SHELL := bash
.DEFAULT_GOAL := help

# ---- platform -----------------------------------------------------------
ifeq ($(OS),Windows_NT)
  VENV_BIN := .venv/Scripts
  # docker.exe needs a Windows path for bind mounts, and Git Bash must not rewrite /data
  HERE := $(CURDIR)
  DOCKER := MSYS_NO_PATHCONV=1 docker
else
  VENV_BIN := .venv/bin
  HERE := $(shell pwd)
  DOCKER := docker
endif
PY := $(VENV_BIN)/python
UNAME := $(shell uname -s 2>/dev/null)

# ---- HydraDB --------------------------------------------------------------
HYDRADB_IMAGE := ghcr.io/hydra-db/hydradb:0.5.0
HYDRADB_NAME  := hydradb
HYDRADB_DIR   := .hydradb

# ---- eval knobs -----------------------------------------------------------
# Default `make eval`: rerun exactly the 49 scored test questions on both systems.
# N=20 / N=300 / N=all runs that many split questions instead; SYSTEM=hybrid runs one system.
N ?=
SYSTEM ?= baseline hybrid
SPLIT ?= test
IDS ?= $(if $(N),,$(if $(filter test,$(SPLIT)),results/scored_ids.json))
# A rerun writes its own answers, so it never resumes from the committed scored answers.
RUN_ID ?= rerun_$(SPLIT)
EVAL_ARGS := --split $(SPLIT) --run-id $(RUN_ID) $(if $(N),--n $(N)) $(if $(IDS),--ids $(IDS))

.PHONY: help setup hydradb-up hydradb-down hydradb-reset hydradb-logs smoke \
        data splits index ingest eval report site demo test

help: ## List targets
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN{FS=":.*?## "}{printf "  %-15s %s\n", $$1, $$2}'

setup: ## venv (Python 3.11), deps, spaCy model, requirements.lock
	@if command -v uv >/dev/null 2>&1; then uv venv --seed --python 3.11 .venv; \
	 else python3.11 -m venv .venv; fi
	$(PY) -m pip install --upgrade pip
	$(PY) -m pip install torch --index-url https://download.pytorch.org/whl/cpu
	$(PY) -m pip install -e ".[dev]"
	$(PY) -m spacy download en_core_web_sm
	$(PY) -m pip freeze --exclude-editable > requirements.lock
	$(PY) -c "import selfgraph, spacy; spacy.load('en_core_web_sm'); print('setup OK')"

hydradb-up: ## Start HydraDB 0.5.0 in Docker and wait for /readyz
	@mkdir -p $(HYDRADB_DIR)/store
	@test -s $(HYDRADB_DIR)/auth-token || \
	  { python3 -c "import secrets;print(secrets.token_hex(32))" 2>/dev/null || python -c "import secrets;print(secrets.token_hex(32))"; } > $(HYDRADB_DIR)/auth-token
	@chmod 600 $(HYDRADB_DIR)/auth-token
	@if [ "$(UNAME)" = "Linux" ]; then sudo chown -R 10001:10001 $(HYDRADB_DIR)/store $(HYDRADB_DIR)/auth-token; fi
	@if [ -n "$$($(DOCKER) ps -q -f name=^$(HYDRADB_NAME)$$)" ]; then echo "hydradb already running"; \
	 elif [ -n "$$($(DOCKER) ps -aq -f name=^$(HYDRADB_NAME)$$)" ]; then $(DOCKER) start $(HYDRADB_NAME) >/dev/null; \
	 else $(DOCKER) run -d --name $(HYDRADB_NAME) \
	  -p 127.0.0.1:7687:7687 -p 127.0.0.1:8443:8443 -p 127.0.0.1:9090:9090 \
	  -v "$(HERE)/$(HYDRADB_DIR)/store:/data" \
	  -v "$(HERE)/$(HYDRADB_DIR)/auth-token:/run/secrets/auth-token:ro" \
	  -e CLOUD_PROVIDER=local -e LOCAL_PATH=/data \
	  -e GRAPH_NAMESPACE=default -e GRAPH_ID=default \
	  -e GRAPH_CELL_ID=cell-0 -e GRAPH_CELLS=cell-0 -e GRAPH_NODE_ID=node-0 \
	  -e GRAPH_ADVERTISED_BOLT_ADDR=127.0.0.1:7687 \
	  -e GRAPH_BOLT_NODE_ADDRESSES=node-0=127.0.0.1:7687 \
	  -e GRAPH_AUTH_TOKEN_FILE=/run/secrets/auth-token -e GRAPH_ALLOW_PLAINTEXT=true \
	  -e GRAPH_WAL_FLUSH_INTERVAL_MS=1 -e GRAPH_USAGE_REPORT_ENABLED=false -e GRAPH_MAX_QUERY_RUNTIME_MS=120000 \
	  $(HYDRADB_IMAGE) >/dev/null; fi
	@for i in $$(seq 1 90); do \
	  if curl -fsS http://127.0.0.1:9090/readyz >/dev/null 2>&1; then echo READY; exit 0; fi; sleep 1; done; \
	  echo "HydraDB not ready after 90s; see: docker logs $(HYDRADB_NAME)"; exit 1

hydradb-down: ## Stop HydraDB cleanly (never kill it)
	-$(DOCKER) stop -t 60 $(HYDRADB_NAME)

hydradb-reset: ## Stop, remove container, wipe the store, start again (re-ingest after)
	-$(DOCKER) stop -t 60 $(HYDRADB_NAME)
	-$(DOCKER) rm $(HYDRADB_NAME)
	@if [ "$(UNAME)" = "Linux" ]; then sudo rm -rf $(HYDRADB_DIR)/store; else rm -rf $(HYDRADB_DIR)/store; fi
	rm -rf .stamps/ingest*
	$(MAKE) hydradb-up

hydradb-logs: ## Tail HydraDB container logs
	$(DOCKER) logs --tail 50 $(HYDRADB_NAME)

smoke: ## SelfGraph -> HydraDB smoke test (one paragraph in, retrieved back)
	$(PY) -m petra.graph.smoke

data: ## Download MultiHop-RAG (corpus + queries) to data/raw
	$(PY) -m petra.data data

splits: data ## Build seeded dev/test splits (refuses to change committed ones)
	$(PY) -m petra.data splits

index: cache/index/meta.json ## Build the baseline embedding index (bge-small, all 609 articles)

cache/index/meta.json: data/raw/corpus.json petra/baseline/chunk.py
	$(PY) -m petra.baseline.index

data/raw/corpus.json:
	$(PY) -m petra.data data

ingest: .stamps/ingest-default ## SelfGraph ingest of all 609 articles into HydraDB (resumable)

.stamps/ingest-default:
	set -o pipefail; $(PY) -m petra.graph.ingest --namespace default --log results/ingest.jsonl --stamp $@ 2>&1 | tee -a results/ingest.log

# Graph systems need the ingested graph; the baseline only needs the index.
EVAL_DEPS := index $(if $(filter-out baseline,$(SYSTEM)),.stamps/ingest-default)

eval: $(EVAL_DEPS) ## Rerun the 49 scored questions on both systems -> results/rerun_test.md. Vars: N=, SYSTEM=, SPLIT=, IDS=, RUN_ID=
	@for s in $(SYSTEM); do $(PY) -m petra.eval.run --system $$s $(EVAL_ARGS) || exit 1; done
	$(PY) -m petra.eval.report --split $(SPLIT) --run-id $(RUN_ID) --out results/$(RUN_ID).md > /dev/null
	@echo "wrote results/$(RUN_ID).md (compare with results/results.md)"

report: ## Regenerate results/results.md from saved answers, no LLM calls
	$(PY) -m petra.eval.report --split $(SPLIT)

site: ## Inline saved answers into site/index.html, no LLM calls
	$(PY) -m petra.app.build_site

demo: site ## Serve the case board at http://127.0.0.1:8000 (static page over saved answers)
	$(PY) -m http.server 8000 --bind 127.0.0.1 --directory site

test: ## Run pytest
	$(PY) -m pytest -q
