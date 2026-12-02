# MiniXchange helper commands. Run `make` to list them.
.DEFAULT_GOAL := help
.PHONY: help versions airflow-setup airflow-up airflow-down airflow-test risk-up risk-down risk-logs risk-health s3-up s3-down airflow-test-backup up down rebuild logs ps health psql dev grafana

help: ## Show this list
	@awk -F ':.*## ' '/^[a-z0-9-]+:.*## / {printf "  %-14s %s\n", $$1, $$2}' $(MAKEFILE_LIST)

versions: ## Print installed software versions (compare with README.Technologies.MD)
	./scripts/versions.sh

airflow-setup: ## One-time Airflow setup: virtual environment and metadata database
	./airflow/setup.sh

airflow-up: ## Start Airflow (UI on http://localhost:8090); ClickHouse must be running
	./airflow/start.sh

airflow-down: ## Stop Airflow
	./airflow/stop.sh

DAY ?= $(shell date -d yesterday +%F)
airflow-test: ## Run the EOD load once for a data day: make airflow-test DAY=2026-11-21
	@cd airflow && bash -c 'source env.sh && airflow dags test minixchange_eod_load $$(date -d "$(DAY) + 1 day" +%F)'

airflow-test-backup: ## Run the S3 backup once for a data day: make airflow-test-backup DAY=2026-11-21
	@cd airflow && bash -c 'source env.sh && airflow dags test minixchange_s3_backup $$(date -d "$(DAY) + 1 day" +%F)'

risk-up: ## Build and start the Java risk service (http://localhost:8082/actuator/health)
	cd riskservice && podman-compose down && podman-compose up -d --build

risk-down: ## Stop the Java risk service
	cd riskservice && podman-compose down

risk-logs: ## Follow the Java risk service log
	podman logs -f minix-riskservice

risk-health: ## Ask the risk service for its health
	@curl -s -w '  (HTTP %{http_code})\n' http://localhost:8082/actuator/health

s3-up: ## Start local S3 storage (RustFS): API localhost:9100, console localhost:9101/rustfs/console/
	cd rustfs && podman-compose up -d

s3-down: ## Stop local S3 storage (data is kept in a volume)
	cd rustfs && podman-compose down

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
