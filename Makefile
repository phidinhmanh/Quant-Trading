.PHONY: install extract transform load signal pipeline test lint check clean db-up db-down dashboard

# ─── Setup ────────────────────────────────────────────────
install:
	uv sync --all-extras

# ─── Database ─────────────────────────────────────────────
db-up:
	docker compose up -d

db-down:
	docker compose down

# ─── ETL Pipeline ─────────────────────────────────────────
extract:
	uv run python scripts/01_extract.py

transform:
	uv run python scripts/02_transform.py

load:
	uv run python scripts/03_load.py

signal:
	uv run python scripts/04_signal.py

pipeline: extract transform load signal
	@echo "✅ Full pipeline completed"

# ─── Dashboard ────────────────────────────────────────────
dashboard:
	uv run streamlit run streamlit/dashboard.py

# ─── Quality ──────────────────────────────────────────────
test:
	uv run pytest tests/ -v --tb=short

lint:
	uv run ruff check src/
	uv run ruff format --check src/

format:
	uv run ruff format src/

check: lint test
	@echo "✅ All checks passed"

# ─── Cleanup ──────────────────────────────────────────────
clean:
	rm -rf data/bronze/* data/silver/*
	@echo "🧹 Data directories cleaned"
