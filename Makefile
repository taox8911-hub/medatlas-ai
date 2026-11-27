PYTHON ?= python
VENV_PYTHON ?= .venv/bin/python
PYTEST ?= $(VENV_PYTHON) -m pytest
NPM ?= npm

.PHONY: help install install-backend install-frontend migrate dev-api dev-web \
        test test-backend test-frontend lint typecheck format status-scripts \
        smoke up up-cpu up-gpu down logs

help:
	@echo "MedAtlas AI targets"
	@echo "  install          Create .venv and install backend + frontend dependencies"
	@echo "  migrate          Apply Alembic migrations"
	@echo "  dev-api          Run FastAPI on :8000 (reload)"
	@echo "  dev-web          Run Vite on :5173"
	@echo "  test             Run backend + frontend tests"
	@echo "  lint             Ruff + ESLint"
	@echo "  typecheck        Mypy + TypeScript"
	@echo "  smoke            Smoke test a running API (PASSWORD=<admin password>)"
	@echo "  up               Start the Docker Compose stack (CPU)"
	@echo "  up-gpu           Start with GPU OCR worker overrides"
	@echo "  down             Stop and remove the stack"
	@echo "Windows: make VENV_PYTHON=.venv/Scripts/python.exe <target>"

install: install-backend install-frontend

install-backend:
	$(PYTHON) -m venv .venv
	$(VENV_PYTHON) -m pip install --upgrade pip
	$(VENV_PYTHON) -m pip install -r backend/requirements.txt -r backend/requirements-dev.txt

install-frontend:
	cd frontend && $(NPM) ci

migrate:
	cd backend && ../$(VENV_PYTHON) -m alembic upgrade head

dev-api:
	cd backend && ../$(VENV_PYTHON) -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

dev-web:
	cd frontend && $(NPM) run dev

test: test-backend test-frontend

test-backend:
	$(PYTEST) -q

test-frontend:
	cd frontend && $(NPM) test

lint:
	$(VENV_PYTHON) -m ruff check backend modules tests scripts
	$(VENV_PYTHON) -m ruff format --check backend modules tests scripts
	cd frontend && $(NPM) run lint

typecheck:
	$(VENV_PYTHON) -m mypy backend/app
	cd frontend && $(NPM) run typecheck

format:
	$(VENV_PYTHON) -m ruff format backend modules tests scripts

status-scripts:
	$(VENV_PYTHON) scripts/check_environment.py
	$(VENV_PYTHON) scripts/check_gpu.py || true
	$(VENV_PYTHON) scripts/health_check.py || true

smoke:
	$(VENV_PYTHON) scripts/smoke_test.py --password "$(PASSWORD)"

up:
	docker compose -f docker-compose.yml -f docker-compose.cpu.yml up -d --build

up-gpu:
	docker compose -f docker-compose.yml -f docker-compose.gpu.yml up -d --build

down:
	docker compose down

logs:
	docker compose logs -f --tail=200
