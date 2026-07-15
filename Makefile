.PHONY: dev backend frontend test e2e evaluate audit build

dev:
	@echo "Run 'make backend' and 'make frontend' in separate terminals."

backend:
	cd backend && .venv/bin/uvicorn app.main:app --reload --port 8000

frontend:
	cd frontend && npm run dev

test:
	cd backend && .venv/bin/ruff check app tests && .venv/bin/pytest
	cd frontend && npm run typecheck && npm test

e2e:
	cd frontend && npm run test:e2e

evaluate:
	cd backend && .venv/bin/python -m app.evaluate

audit:
	cd backend && .venv/bin/pip-audit --local
	cd frontend && npm audit --audit-level=moderate

build:
	cd frontend && npm run build
