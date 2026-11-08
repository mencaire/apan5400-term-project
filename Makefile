# Common tasks. Run `make help` to list them.
.PHONY: help setup doctor up down reset-db mongo-shell psql lab test lint format pipeline serve clean

PY := .venv/bin/python
NOTEBOOKS := notebooks/01_extract.ipynb notebooks/02_transform_spark.ipynb notebooks/03_load_databases.ipynb

help:  ## List available commands
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  %-10s %s\n", $$1, $$2}'

setup:  ## Create .venv from uv.lock (same versions for everyone), Jupyter kernel, .env
	uv sync --extra dev
	.venv/bin/python -m ipykernel install --user --name nycstay --display-name "Python (nycstay)"
	-.venv/bin/nbstripout --install  # needs a git repo; harmless to skip before `git clone`
	@test -f .env || (cp .env.example .env && echo "Created .env from .env.example")

doctor:  ## Check Python, Java, Docker, both databases, and raw data on this machine
	$(PY) -m nycstay.doctor

up:  ## Start MongoDB and PostgreSQL in Docker
	docker compose up -d

down:  ## Stop the databases (data is kept in Docker volumes)
	docker compose down

reset-db:  ## Delete the database volumes and start fresh (re-run notebook 03 after)
	docker compose down -v
	docker compose up -d

mongo-shell:  ## Open mongosh inside the MongoDB container (no local install needed)
	docker compose exec mongo sh -c 'mongosh -u "$$MONGO_INITDB_ROOT_USERNAME" -p "$$MONGO_INITDB_ROOT_PASSWORD" nycstay --authenticationDatabase admin'

psql:  ## Open psql inside the PostgreSQL container (no local install needed)
	docker compose exec postgres sh -c 'psql -U "$$POSTGRES_USER" -d "$$POSTGRES_DB"'

lab:  ## Open JupyterLab
	.venv/bin/jupyter lab notebooks/

test:  ## Run the test suite (Spark tests skip when Java is missing)
	$(PY) -m pytest

lint:  ## Check code and notebooks with ruff
	.venv/bin/ruff check src tests notebooks

format:  ## Auto-format code with ruff
	.venv/bin/ruff format src tests

pipeline:  ## Run notebooks 01-03 end to end (needs `make up`)
	for nb in $(NOTEBOOKS); do .venv/bin/jupyter nbconvert --to notebook --execute --inplace $$nb || exit 1; done

serve:  ## Run the Flask API + web UI on http://localhost:5000
	$(PY) -m nycstay.api

clean:  ## Remove derived data (curated + gold); raw data is never touched
	rm -rf data/curated data/gold
