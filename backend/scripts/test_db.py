"""Setzt die Testdatenbank neu auf: löscht sie, legt sie an und spielt alle Migrationen ein.

Die Tests laufen nicht mehr gegen die Entwicklungsdatenbank. Der Name muss auf `_test` enden.
Sonst bricht das Skript ab, damit nie eine echte Datenbank gelöscht wird.

Aufruf mit der Besitzer-Verbindung in SENTINEL_TEST_OWNER_URL:
    uv run python scripts/test_db.py
"""

from __future__ import annotations

import asyncio
import os
import re
import subprocess
import sys
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine

BACKEND_DIR = Path(__file__).resolve().parents[1]
NAME_PATTERN = re.compile(r"[a-z0-9_]+_test")


async def _recreate(admin_url: str, name: str, owner: str) -> None:
    engine = create_async_engine(admin_url, isolation_level="AUTOCOMMIT")
    try:
        async with engine.connect() as conn:
            await conn.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
            await conn.execute(text(f'CREATE DATABASE "{name}" OWNER "{owner}"'))
    finally:
        await engine.dispose()


def main() -> int:
    owner_url = os.environ.get("SENTINEL_TEST_OWNER_URL")
    if not owner_url:
        print("SENTINEL_TEST_OWNER_URL fehlt.")
        return 2
    url = make_url(owner_url)
    name = url.database or ""
    if not NAME_PATTERN.fullmatch(name):
        print("Der Datenbankname muss auf _test enden. Abbruch.")
        return 2
    admin_url = url.set(database="postgres").render_as_string(hide_password=False)
    asyncio.run(_recreate(admin_url, name, url.username or ""))
    env = {**os.environ, "SENTINEL_MIGRATION_DATABASE_URL": owner_url}
    result = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=BACKEND_DIR,
        env=env,
        check=False,
    )
    if result.returncode != 0:
        print("Migrationen fehlgeschlagen.")
        return result.returncode
    print(f"Testdatenbank {name} ist neu aufgesetzt.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
