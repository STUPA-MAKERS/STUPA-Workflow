"""Helpers of the tests that downgrade the database below the drop of the old role tables."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from typing import Any

from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, text

#: The last revision with the eleven old role tables; 89ccf09d67b8 drops them and its
#: downgrade gives them back without a row (spec 003564).
LAST_OLD_ROLE_TABLES = "7b2b903d54bd"


def _seed_module() -> Any:
    path = Path(__file__).resolve().parents[1] / "migrations" / "versions" / "0002_seed.py"
    spec = importlib.util.spec_from_file_location("_seed_0002", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def down(alembic_cfg: Config, engine: Engine, revision: str) -> None:
    """Downgrade to ``revision``; below 89ccf09d67b8 the seeded global roles come back.

    A test of an older migration needs the global roles of the seed, which the empty
    tables of the downgrade no longer hold.
    """
    command.downgrade(alembic_cfg, LAST_OLD_ROLE_TABLES)
    seed = _seed_module()
    with engine.begin() as conn:
        for key, role_id in seed.ROLE_IDS.items():
            conn.execute(
                text(
                    "INSERT INTO role (id, key, name_i18n) VALUES (:i, :k, CAST(:n AS jsonb)) "
                    "ON CONFLICT DO NOTHING"
                ),
                {"i": role_id, "k": key, "n": json.dumps(seed.ROLE_NAMES[key])},
            )
            for perm in seed.ROLE_PERMISSIONS.get(key, ()):
                conn.execute(
                    text(
                        "INSERT INTO role_permission (role_id, permission) VALUES (:i, :p) "
                        "ON CONFLICT DO NOTHING"
                    ),
                    {"i": role_id, "p": perm},
                )
    command.downgrade(alembic_cfg, revision)
