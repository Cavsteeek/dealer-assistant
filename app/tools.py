"""The tools. These are the ONLY things the LLM can do to your data.

A tool is just a normal Python function plus a description the LLM can read.
The LLM never writes SQL. It picks a tool and fills in arguments, and the SQL
below is fixed, parameterized, and runs on a read-only connection.

Both the workflow and the agent reuse these same functions. The difference
between them is only WHO decides which function to call: your code (workflow)
or the model (agent).
"""
from typing import Any, Optional

from app.db import get_conn

COLUMNS = """
    id, make, model, year, body_type, price_ngn, mileage_km, condition,
    color, transmission, status, (CURRENT_DATE - date_added) AS days_in_stock
"""

# Allow-lists. Column names cannot be passed as SQL parameters, so anything that
# ends up inside the SQL text must come from these fixed dictionaries, never
# straight from the model.
SORTABLE = {"price": "price_ngn", "year": "year", "mileage": "mileage_km", "days_in_stock": "days_in_stock"}
GROUPABLE = {"make": "make", "body_type": "body_type", "condition": "condition", "status": "status", "year": "year"}


def _int(value: Any) -> Optional[int]:
    """The model sends numbers as floats (5000000.0). Convert them back to int."""
    return None if value is None else int(value)


def _present(row: dict) -> dict:
    """Add a ready-formatted price so the LLM copies it instead of formatting naira itself."""
    row["price_display"] = f"₦{row['price_ngn']:,}"
    return row


# --------------------------------------------------------------------------- tools

def search_cars(
    make: Optional[str] = None,
    model: Optional[str] = None,
    body_type: Optional[str] = None,
    min_price: Optional[int] = None,
    max_price: Optional[int] = None,
    min_year: Optional[int] = None,
    max_year: Optional[int] = None,
    condition: Optional[str] = None,
    status: Optional[str] = "available",
    sort_by: Optional[str] = "price",
    sort_order: Optional[str] = "asc",
    limit: Optional[int] = 10,
) -> dict:
    clauses: list[str] = []
    params: list[Any] = []

    # Every user-controlled VALUE goes in params and is passed to Postgres separately (%s).
    if make:
        clauses.append("lower(make) = lower(%s)")
        params.append(make)
    if model:
        clauses.append("model ILIKE %s")
        params.append(f"%{model}%")
    if body_type:
        clauses.append("lower(body_type) = lower(%s)")
        params.append(body_type)
    if min_price is not None:
        clauses.append("price_ngn >= %s")
        params.append(_int(min_price))
    if max_price is not None:
        clauses.append("price_ngn <= %s")
        params.append(_int(max_price))
    if min_year is not None:
        clauses.append("year >= %s")
        params.append(_int(min_year))
    if max_year is not None:
        clauses.append("year <= %s")
        params.append(_int(max_year))
    if condition:
        clauses.append("lower(condition) = lower(%s)")
        params.append(condition)
    if status and status != "any":
        clauses.append("status = %s")
        params.append(status)

    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    order_col = SORTABLE.get(sort_by or "price", "price_ngn")          # allow-list lookup
    direction = "DESC" if (sort_order or "").lower() == "desc" else "ASC"
    limit = max(1, min(_int(limit) or 10, 25))                          # never return more than 25 rows
    params.append(limit)

    # count(*) OVER () is the total number of matches BEFORE LIMIT is applied. Without it, the model
    # sees 10 rows and presents them as the complete answer even when 11+ cars matched.
    sql = (
        f"SELECT {COLUMNS}, count(*) OVER () AS total_matches FROM cars {where} "
        f"ORDER BY {order_col} {direction}, id LIMIT %s"
    )
    with get_conn(read_only=True) as conn:
        rows = conn.execute(sql, params).fetchall()
    total = rows[0]["total_matches"] if rows else 0
    for r in rows:
        del r["total_matches"]
    return {"count": len(rows), "total_matches": total, "cars": [_present(r) for r in rows]}


def get_car(car_id: int) -> dict:
    with get_conn(read_only=True) as conn:
        row = conn.execute(f"SELECT {COLUMNS} FROM cars WHERE id = %s", (_int(car_id),)).fetchone()
    if not row:
        return {"error": f"No car with id {car_id}"}
    return {"car": _present(row)}


def compare_cars(car_ids: list[int]) -> dict:
    ids = [int(i) for i in car_ids][:4]  # comparing more than 4 at once is not useful
    with get_conn(read_only=True) as conn:
        rows = conn.execute(
            f"SELECT {COLUMNS} FROM cars WHERE id = ANY(%s) ORDER BY id", (ids,)
        ).fetchall()
    found = {r["id"] for r in rows}
    return {"cars": [_present(r) for r in rows], "missing_ids": [i for i in ids if i not in found]}


def get_inventory_stats(group_by: Optional[str] = "make", status: Optional[str] = "available") -> dict:
    column = GROUPABLE.get(group_by or "make", "make")                  # allow-list lookup
    where, params = ("", [])
    if status and status != "any":
        where, params = "WHERE status = %s", [status]

    sql = f"""
        SELECT {column} AS label,
               count(*)                                      AS cars,
               round(avg(price_ngn))::bigint                 AS avg_price_ngn,
               min(price_ngn)                                AS cheapest_ngn,
               max(price_ngn)                                AS priciest_ngn,
               round(avg(CURRENT_DATE - date_added))::int    AS avg_days_in_stock
        FROM cars {where}
        GROUP BY {column}
        ORDER BY cars DESC, label
    """
    with get_conn(read_only=True) as conn:
        rows = conn.execute(sql, params).fetchall()
    for r in rows:
        r["avg_price_display"] = f"₦{r['avg_price_ngn']:,}"
    return {"grouped_by": group_by or "make", "groups": rows}


# ----------------------------------------------------------- what the LLM gets to read
# Each declaration is a JSON-Schema description of the function. The model never sees
# the Python code, only this name, description and parameter list, so write them clearly.

TOOLS: dict[str, dict] = {
    "search_cars": {
        "fn": search_cars,
        "declaration": {
            "name": "search_cars",
            "description": (
                "Search the dealer's inventory with optional filters. Returns matching cars with "
                "price, year, mileage, condition, status and days_in_stock. Defaults to cars with "
                "status 'available'. Use status 'any' to include sold and reserved cars."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "make": {"type": "string", "description": "Brand, e.g. Toyota, Honda, Lexus"},
                    "model": {"type": "string", "description": "Model name, e.g. Camry, RX 350"},
                    "body_type": {"type": "string", "description": "sedan, suv, van, pickup or hatchback"},
                    "min_price": {"type": "integer", "description": "Minimum price in naira (whole number)"},
                    "max_price": {"type": "integer", "description": "Maximum price in naira (whole number)"},
                    "min_year": {"type": "integer"},
                    "max_year": {"type": "integer"},
                    "condition": {"type": "string", "description": "'Tokunbo' or 'Nigerian used'"},
                    "status": {"type": "string", "description": "available (default), reserved, sold or any"},
                    "sort_by": {"type": "string", "description": "price, year, mileage or days_in_stock"},
                    "sort_order": {"type": "string", "description": "asc or desc"},
                    "limit": {"type": "integer", "description": "Max rows to return (1-25, default 10)"},
                },
            },
        },
    },
    "get_car": {
        "fn": get_car,
        "declaration": {
            "name": "get_car",
            "description": "Get full details of one car by its id.",
            "parameters": {
                "type": "object",
                "properties": {"car_id": {"type": "integer", "description": "The car's id"}},
                "required": ["car_id"],
            },
        },
    },
    "compare_cars": {
        "fn": compare_cars,
        "declaration": {
            "name": "compare_cars",
            "description": "Fetch 2-4 cars side by side by id so they can be compared on price, year, mileage and so on.",
            "parameters": {
                "type": "object",
                "properties": {
                    "car_ids": {"type": "array", "items": {"type": "integer"}, "description": "Ids of the cars to compare"}
                },
                "required": ["car_ids"],
            },
        },
    },
    "get_inventory_stats": {
        "fn": get_inventory_stats,
        "declaration": {
            "name": "get_inventory_stats",
            "description": (
                "Aggregate numbers for the inventory grouped by one field: number of cars, average, "
                "cheapest and priciest price, and average days in stock. Use for questions like "
                "'how many SUVs do I have' or 'which brand sits longest'."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "group_by": {"type": "string", "description": "make, body_type, condition, status or year"},
                    "status": {"type": "string", "description": "available (default), reserved, sold or any"},
                },
            },
        },
    },
}


def run_tool(name: str, args: Optional[dict]) -> dict:
    """Run a tool by name. Errors are returned as data, not raised.

    If the model asks for a tool that doesn't exist or passes a bad argument, we
    hand the error text back to it. Models usually read the message and correct
    themselves on the next step, instead of the whole request crashing.
    """
    spec = TOOLS.get(name)
    if spec is None:
        return {"error": f"Unknown tool '{name}'. Available: {', '.join(TOOLS)}"}
    try:
        return spec["fn"](**(args or {}))
    except TypeError as e:
        return {"error": f"Bad arguments for {name}: {e}"}
    except Exception as e:  # noqa: BLE001 - deliberately broad, see docstring
        return {"error": f"{type(e).__name__}: {e}"}
