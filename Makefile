.DEFAULT_GOAL := help

COMPOSE ?= docker compose

.PHONY: help start stop build ui lock status logs

help:
	@printf '%s\n' \
	  'make start   Build/start the Docker backend; remove the old frontend container' \
	  'make ui      Run Streamlit locally in this terminal (Ctrl+C stops it)' \
	  'make stop    Stop the Docker backend' \
	  'make build   Build the backend without starting it' \
	  'make lock    Regenerate the two runtime dependency files (requires uv)' \
	  'make status  Show backend status' \
	  'make logs    Follow backend logs (Ctrl+C exits the log viewer)'

start:
	$(COMPOSE) up -d --build --remove-orphans api
	@printf '%s\n' 'API docs: http://localhost:8000/docs' 'Run make ui for the frontend (Ctrl+C stops it).'

ui:
	uv venv --allow-existing --python 3.12 .venv-ui
	uv pip install --python .venv-ui/bin/python --require-hashes -r src/ui/requirements.txt
	.venv-ui/bin/python -m streamlit run src/ui/app.py --server.address=127.0.0.1

stop:
	$(COMPOSE) stop api

build:
	$(COMPOSE) build api

lock:
	python3 scripts/lock_runtime.py

status:
	$(COMPOSE) ps -a api

logs:
	$(COMPOSE) logs --follow --tail 100 api
