"""Programmatic Alembic upgrade (used at startup when AUTO_MIGRATE=true)."""

from __future__ import annotations

from alembic import command
from alembic.config import Config

from app.config import BACKEND_DIR


def alembic_config() -> Config:
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    return cfg


def upgrade_to_head() -> None:
    command.upgrade(alembic_config(), "head")


if __name__ == "__main__":
    upgrade_to_head()
