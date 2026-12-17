# Thin wrapper over scripts/dev.py (which also works on Windows without make).
.PHONY: setup dev check eval e2e security up down

setup: ; python scripts/dev.py setup
dev: ; python scripts/dev.py dev
check: ; python scripts/dev.py check
eval: ; python scripts/dev.py eval
e2e: ; python scripts/dev.py e2e
security: ; python scripts/dev.py security
up: ; docker compose up --build
down: ; docker compose down
