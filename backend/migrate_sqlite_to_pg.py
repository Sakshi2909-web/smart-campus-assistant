"""Idempotent data migration from local SQLite (campus.db) to PostgreSQL (DATABASE_URL).

Preserves all primary keys, foreign-key relationships, auth records, student records,
events, notices, documents/chunks, chat history, and Scrapingdog tables, then resets
PostgreSQL sequences. Does NOT delete the source SQLite database.
"""

from __future__ import annotations

import os
import sys
from datetime import date, datetime
from pathlib import Path

from sqlalchemy import Boolean, Date, DateTime, create_engine, inspect, select, text

sys.path.insert(0, str(Path(__file__).resolve().parent))
from app.config import settings
from app.database import Base
from app import models  # noqa: F401 - ensure all models are registered on Base.metadata


def _coerce_value(col, val):
    if val is None:
        return None
    col_type = col.type
    if isinstance(col_type, Boolean):
        return bool(val)
    if isinstance(col_type, DateTime) and isinstance(val, str):
        return datetime.fromisoformat(val.replace("Z", "+00:00"))
    if isinstance(col_type, Date) and not isinstance(col_type, DateTime) and isinstance(val, str):
        return date.fromisoformat(val[:10])
    return val


def migrate(sqlite_path: str = "campus.db", pg_url: str | None = None) -> None:
    pg_url = pg_url or settings.DATABASE_URL
    if not pg_url.startswith("postgresql"):
        raise RuntimeError(f"Target DATABASE_URL must be PostgreSQL, got: {pg_url}")
    if not os.path.exists(sqlite_path):
        raise FileNotFoundError(f"Source SQLite database not found: {sqlite_path}")

    src_engine = create_engine(f"sqlite:///{sqlite_path}")
    dst_engine = create_engine(pg_url, pool_pre_ping=True)

    src_tables = set(inspect(src_engine).get_table_names())
    dst_tables = set(inspect(dst_engine).get_table_names())

    print(f"Migrating from SQLite ({sqlite_path}) -> PostgreSQL ({pg_url.split('@')[-1]})")
    print("-" * 68)

    with src_engine.connect() as src_conn, dst_engine.begin() as dst_conn:
        for table in Base.metadata.sorted_tables:
            tname = table.name
            if tname not in src_tables:
                print(f"{tname:<24} | skipped (not in SQLite)")
                continue
            if tname not in dst_tables:
                raise RuntimeError(f"Table '{tname}' missing in PostgreSQL. Run 'alembic upgrade head' first.")

            src_cols = {c["name"] for c in inspect(src_engine).get_columns(tname)}
            common_cols = [c for c in table.columns if c.name in src_cols]

            rows = src_conn.execute(select(*[table.c[c.name] for c in common_cols])).mappings().all()
            existing_ids = set()
            if "id" in table.c:
                existing_ids = set(dst_conn.execute(select(table.c.id)).scalars().all())

            to_insert = []
            for r in rows:
                if "id" in r and r["id"] in existing_ids:
                    continue
                row_dict = {c.name: _coerce_value(c, r[c.name]) for c in common_cols}
                to_insert.append(row_dict)

            if to_insert:
                dst_conn.execute(table.insert(), to_insert)

            if "id" in table.c:
                dst_conn.execute(
                    text(
                        f"SELECT setval(pg_get_serial_sequence('{tname}', 'id'), "
                        f"COALESCE((SELECT MAX(id) FROM {tname}), 1), "
                        f"(SELECT COUNT(*) > 0 FROM {tname}))"
                    )
                )

            src_count = len(rows)
            dst_count = dst_conn.execute(text(f"SELECT COUNT(*) FROM {tname}")).scalar_one()
            print(f"{tname:<24} | SQLite: {src_count:<5} | Inserted: {len(to_insert):<5} | PostgreSQL: {dst_count:<5}")
            if dst_count < src_count:
                raise RuntimeError(f"Row count mismatch on '{tname}': SQLite={src_count}, PG={dst_count}")

    print("-" * 68)
    print("SQLite -> PostgreSQL migration and verification completed successfully.")


if __name__ == "__main__":
    migrate()
