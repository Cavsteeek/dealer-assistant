"""Database access: connections and table creation.

We use psycopg (v3) with plain SQL instead of an ORM. For an assistant whose
tools run a handful of known queries, plain SQL is easier to read and to
explain in an interview.
"""
import psycopg
from psycopg.rows import dict_row

from app.config import DATABASE_URL

SCHEMA = """
CREATE TABLE IF NOT EXISTS cars (
    id            SERIAL PRIMARY KEY,
    make          TEXT    NOT NULL,
    model         TEXT    NOT NULL,
    year          INTEGER NOT NULL,
    body_type     TEXT    NOT NULL,            -- sedan, suv, van, pickup, hatchback
    price_ngn     BIGINT  NOT NULL,            -- whole naira, no decimals
    mileage_km    INTEGER NOT NULL,
    condition     TEXT    NOT NULL,            -- 'Tokunbo' (foreign used) or 'Nigerian used'
    color         TEXT    NOT NULL,
    transmission  TEXT    NOT NULL,
    status        TEXT    NOT NULL DEFAULT 'available',   -- available, reserved, sold
    date_added    DATE    NOT NULL DEFAULT CURRENT_DATE
);
CREATE INDEX IF NOT EXISTS idx_cars_price ON cars (price_ngn);
CREATE INDEX IF NOT EXISTS idx_cars_make  ON cars (lower(make));
"""


def get_conn(read_only: bool = False) -> psycopg.Connection:
    """Open a connection. Use it as `with get_conn() as conn:` (commits, then closes).

    read_only=True makes Postgres itself reject any INSERT/UPDATE/DELETE on this
    connection. The agent's tools use it, so even a bug in a tool (or a clever
    prompt) cannot change inventory. That is a guardrail enforced by the database,
    not by hoping the LLM behaves.
    """
    conn = psycopg.connect(DATABASE_URL, row_factory=dict_row)
    conn.read_only = read_only
    return conn


def init_db() -> None:
    """Create the table, then fill it with demo data if it is empty."""
    from app.seed import seed_if_empty  # imported here to avoid a circular import

    with get_conn() as conn:
        conn.execute(SCHEMA)
    seed_if_empty()
