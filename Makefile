# MiniXchange helper commands. Run `make` to list them.
.DEFAULT_GOAL := help
.PHONY: help versions up down rebuild logs ps health psql dev grafana

help: ## Show this list
	@awk -F ':.*## ' '/^[a-z-]+:.*## / {printf "  %-9s %s\n", $$1, $$2}' $(MAKEFILE_LIST)

versions: ## Print installed software versions (compare with README.Technologies.MD)
	./scripts/versions.sh

up: ## Start the web app container
	podman-compose up -d

down: ## Stop and remove the web app container
	podman-compose down

rebuild: ## Rebuild the image and replace the container after code changes
	podman-compose down
	podman-compose up -d --build
	@$(MAKE) --no-print-directory health

logs: ## Follow the web app logs
	podman logs -f minix-webapp

ps: ## Show running containers
	podman ps

health: ## Check the web app is answering
	@for i in 1 2 3 4 5 6 7 8 9 10; do curl -sf -m 2 localhost:8000/health && echo && exit 0; sleep 1; done; echo 'web app not answering' >&2; exit 1

psql: ## Open psql on the minixchange database
	@psql "$$(grep ^DATABASE_URL webapp/.env | cut -d= -f2-)"

dev: ## Run the app from the venv with auto-reload on :8001 (no container)
	cd webapp && .venv/bin/uvicorn app.main:app --reload --port 8001

grafana: ## Install/refresh the Grafana dashboard (asks for sudo)
	sudo ./grafana/install.sh
