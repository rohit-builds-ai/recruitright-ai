#!/usr/bin/env python3
# ruff: noqa: S603, S607  (developer task runner: fixed commands, tools resolved from PATH)
"""Cross-platform task runner (works on Windows without `make`).

python scripts/dev.py setup     install backend (uv) and frontend (npm) dependencies
python scripts/dev.py dev       run backend :8000 and frontend :3000 together (Ctrl+C stops both)
python scripts/dev.py check     lint, format check, type checks, unit/integration tests, frontend build
python scripts/dev.py eval      run the offline evaluation suite (demo provider)
python scripts/dev.py e2e       Playwright E2E + accessibility tests (needs `dev` running)
python scripts/dev.py security  bandit, pip-audit, npm audit
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKEND = ROOT / "backend"
FRONTEND = ROOT / "frontend"
WINDOWS = os.name == "nt"
NPM = "npm.cmd" if WINDOWS else "npm"
NPX = "npx.cmd" if WINDOWS else "npx"


def run(cmd: list[str], cwd: Path) -> None:
    print(f"\n$ {' '.join(cmd)}    (in {cwd.relative_to(ROOT) or '.'})", flush=True)
    result = subprocess.run(cmd, cwd=cwd, check=False)
    if result.returncode != 0:
        sys.exit(f"FAILED ({result.returncode}): {' '.join(cmd)}")


def require(tool: str, hint: str) -> None:
    if shutil.which(tool) is None:
        sys.exit(f"`{tool}` not found. {hint}")


def setup() -> None:
    require("uv", "Install uv: https://docs.astral.sh/uv/getting-started/installation/")
    require(NPM, "Install Node.js 20+ (LTS): https://nodejs.org/")
    run(["uv", "sync", "--frozen"], BACKEND)
    run([NPM, "ci"], FRONTEND)


def dev() -> None:
    procs = [
        subprocess.Popen(
            ["uv", "run", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000", "--reload"],
            cwd=BACKEND,
        ),
        subprocess.Popen([NPM, "run", "dev", "--", "--port", "3000"], cwd=FRONTEND),
    ]
    print("\nBackend  http://127.0.0.1:8000/docs\nFrontend http://localhost:3000   (Ctrl+C to stop)\n", flush=True)
    try:
        while all(p.poll() is None for p in procs):
            time.sleep(0.5)
    except KeyboardInterrupt:
        pass
    finally:
        for p in procs:
            if p.poll() is None:
                p.terminate()
        for p in procs:
            try:
                p.wait(timeout=10)
            except subprocess.TimeoutExpired:
                p.kill()


def check() -> None:
    run(["uv", "run", "ruff", "check", "app", "tests", "../evals"], BACKEND)
    run(["uv", "run", "ruff", "format", "--check", "app", "tests", "../evals"], BACKEND)
    run(["uv", "run", "mypy", "app"], BACKEND)
    run(["uv", "run", "pytest", "-q", "--cov=app", "--cov-report=term-missing:skip-covered"], BACKEND)
    run([NPM, "run", "lint"], FRONTEND)
    run([NPM, "run", "typecheck"], FRONTEND)
    run([NPM, "run", "build"], FRONTEND)


def evaluate() -> None:
    run(["uv", "run", "python", "../evals/run_eval.py"], BACKEND)


def e2e() -> None:
    run([NPX, "playwright", "test"], FRONTEND)


def security() -> None:
    run(["uv", "run", "bandit", "-q", "-r", "app", "-x", "app/prompts"], BACKEND)
    run(["uv", "run", "pip-audit", "--strict", "--progress-spinner", "off"], BACKEND)
    run([NPM, "audit", "--omit=dev", "--audit-level=high"], FRONTEND)


COMMANDS = {"setup": setup, "dev": dev, "check": check, "eval": evaluate, "e2e": e2e, "security": security}

if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in COMMANDS:
        print(__doc__)
        sys.exit(2)
    COMMANDS[sys.argv[1]]()
