.DEFAULT_GOAL := help

COMPOSE ?= docker compose

.PHONY: help start stop build status logs

help:
	@printf '%s\n' \
	  'make start   Build and start the frontend and API in the background' \
	  'make stop    Stop both services' \
	  'make build   Build images without starting services' \
	  'make status  Show service status, including stopped containers' \
	  'make logs    Follow frontend and API logs (Ctrl+C to exit)'

start:
	$(COMPOSE) up -d --build api frontend
	@printf '%s\n' 'Frontend: http://localhost:8501' 'API docs: http://localhost:8000/docs'

stop:
	$(COMPOSE) stop frontend api

build:
	$(COMPOSE) build api frontend

status:
	$(COMPOSE) ps -a api frontend

logs:
	$(COMPOSE) logs --follow --tail 100 api frontend
