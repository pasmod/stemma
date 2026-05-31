.PHONY: install frontend-install api frontend-dev build docker-build docker-up docker-down db-migrate db-reset build-index-ganjoor build-index-ganjoor-annotated enrich-index

PYTHON := .venv/bin/python3
PIP    := .venv/bin/pip3

LIMIT             ?= 50000
ANNOTATOR_PROVIDER ?= lexicon
POS_MODEL         ?=

install:
	$(PIP) install -r requirements.txt

frontend-install:
	cd frontend && npm install

api:
	cd "$(CURDIR)" && $(PYTHON) -m uvicorn api.main:app --reload --port 47291

frontend-dev:
	cd frontend && npm run dev

build: frontend-install
	cd frontend && npm run build

docker-build:
	docker compose build

docker-up:
	docker compose up

docker-down:
	docker compose down

db-migrate:
	cd "$(CURDIR)" && $(PYTHON) -m alembic upgrade head

db-reset:
	docker compose exec -T postgres psql -U stemma -d postgres -c "DROP DATABASE IF EXISTS stemma;"
	docker compose exec -T postgres psql -U stemma -d postgres -c "CREATE DATABASE stemma;"
	$(MAKE) db-migrate

build-index-ganjoor:
	cd "$(CURDIR)" && $(PYTHON) -m pipeline.build_index --source ganjoor --layer classical_poetry --limit $(LIMIT)

build-index-ganjoor-annotated:
	cd "$(CURDIR)" && $(PYTHON) -m pipeline.build_index --source ganjoor --layer classical_poetry --limit $(LIMIT) --annotate --annotator-provider $(ANNOTATOR_PROVIDER) $(if $(POS_MODEL),--pos-model "$(POS_MODEL)",)

enrich-index:
	cd "$(CURDIR)" && $(PYTHON) -m pipeline.enrich_index --provider $(ANNOTATOR_PROVIDER) $(if $(POS_MODEL),--pos-model "$(POS_MODEL)",)
