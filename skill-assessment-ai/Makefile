.PHONY: help setup dev test lint typecheck clean

help: ## Show this help message
	@echo "Available targets:"
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-15s\033[0m %s\n", $$1, $$2}'

setup: ## Install dependencies and setup project
	@echo "Setting up project..."
	pip install -r requirements.txt
	mkdir -p data
	cp -n .env.example .env || true
	@echo "Setup complete! Edit .env with your configuration."

dev: ## Run backend development server
	@echo "Starting backend server..."
	python -m uvicorn backend.api.main:app --reload --host 127.0.0.1 --port 8000

dev-frontend: ## Run React frontend (Vite)
	@echo "Starting React frontend..."
	@echo "Frontend: http://localhost:5173"
	cd frontend && npm run dev

dev-all: ## Run both backend and frontend
	@echo "Starting backend and frontend..."
	@echo "Backend: http://localhost:8000"
	@echo "Frontend: http://localhost:5173"
	@echo "Starting backend in background..."
	@python -m uvicorn backend.api.main:app --host 127.0.0.1 --port 8000 &
	@sleep 3
	@echo "Starting frontend..."
	@cd frontend && npm run dev

frontend-install: ## Install frontend dependencies
	@echo "Installing frontend dependencies..."
	cd frontend && npm install
	@echo "Frontend dependencies installed!"

test: ## Run tests
	@echo "Running tests..."
	cd backend && pytest tests/ -v --cov=. --cov-report=term-missing

test-unit: ## Run unit tests only
	@echo "Running unit tests..."
	cd backend && pytest tests/unit/ -v

# test-integration: ## Run integration tests only (not yet implemented)
# 	@echo "Running integration tests..."
# 	cd backend && pytest tests/integration/ -v

lint: ## Run code linters
	@echo "Running linters..."
	cd backend && black . --check
	cd backend && ruff check .

format: ## Format code
	@echo "Formatting code..."
	cd backend && black .
	cd backend && ruff check . --fix

typecheck: ## Run type checking
	@echo "Running type checker..."
	cd backend && mypy . --ignore-missing-imports

clean: ## Clean generated files
	@echo "Cleaning..."
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name .pytest_cache -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name .mypy_cache -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete
	rm -rf htmlcov backend/htmlcov
	rm -f .coverage backend/.coverage
	@echo "Clean complete!"
