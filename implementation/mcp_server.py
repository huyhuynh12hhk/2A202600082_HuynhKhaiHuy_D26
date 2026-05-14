import argparse
import json
import os
import sys
from typing import Optional

sys.path.insert(0, os.path.dirname(__file__))

from fastmcp import FastMCP
from fastmcp.server.auth import JWTVerifier
from fastmcp.server.auth.providers.jwt import RSAKeyPair
from db import SQLiteAdapter, ValidationError
from init_db import create_database

DB_PATH = os.path.join(os.path.dirname(__file__), "lab.db")
create_database(DB_PATH)
adapter = SQLiteAdapter(DB_PATH)

# Parse transport args early so we can configure auth before building the server
_parser = argparse.ArgumentParser(add_help=False)
_parser.add_argument("--transport", default="stdio", choices=["stdio", "http", "sse"])
_parser.add_argument("--port", type=int, default=8000)
_parser.add_argument("--host", default="127.0.0.1")
_args, _ = _parser.parse_known_args()

# JWT auth is only activated for HTTP/SSE transports
_auth = None
_access_token = None
if _args.transport in ("http", "sse"):
    _key_pair = RSAKeyPair.generate()
    _access_token = _key_pair.create_token(audience="sqlite-lab")
    _auth = JWTVerifier(public_key=_key_pair.public_key, audience="sqlite-lab")

mcp = FastMCP("SQLite Lab MCP Server", auth=_auth)


@mcp.tool(name="search")
def search(
    table: str,
    filters: Optional[dict] = None,
    columns: Optional[list] = None,
    limit: int = 20,
    offset: int = 0,
    order_by: Optional[str] = None,
    descending: bool = False,
) -> dict:
    """Search rows in a database table with optional filters, column selection, ordering, and pagination.

    Args:
        table: Name of the table to query.
        filters: Dict of {column: {operator: value}} or {column: value} for equality.
                 Operators: eq, ne, lt, lte, gt, gte, like.
        columns: List of column names to return. Returns all columns if omitted.
        limit: Maximum number of rows to return (default 20).
        offset: Number of rows to skip for pagination (default 0).
        order_by: Column name to sort by.
        descending: Sort descending if True (default False).

    Returns:
        Dict with 'table', 'rows', 'count', 'limit', 'offset'.
    """
    try:
        return adapter.search(
            table=table,
            columns=columns,
            filters=filters,
            limit=limit,
            offset=offset,
            order_by=order_by,
            descending=descending,
        )
    except ValidationError as e:
        return {"error": str(e)}


@mcp.tool(name="insert")
def insert(table: str, values: dict) -> dict:
    """Insert a new row into a database table.

    Args:
        table: Name of the table to insert into.
        values: Dict of {column: value} pairs for the new row.

    Returns:
        Dict with 'table', 'id' (generated primary key), and 'inserted' (the values dict).
    """
    try:
        return adapter.insert(table=table, values=values)
    except ValidationError as e:
        return {"error": str(e)}


@mcp.tool(name="aggregate")
def aggregate(
    table: str,
    metric: str,
    column: Optional[str] = None,
    filters: Optional[dict] = None,
    group_by: Optional[str] = None,
) -> list:
    """Run an aggregate query (count, avg, sum, min, max) on a table column.

    Args:
        table: Name of the table to aggregate.
        metric: Aggregate function — one of: count, avg, sum, min, max.
        column: Column to aggregate (required for avg, sum, min, max; ignored for count).
        filters: Optional filters using same format as search tool.
        group_by: Optional column to group results by.

    Returns:
        List of dicts. Each dict has 'value' and optionally the group_by column.
    """
    try:
        return adapter.aggregate(
            table=table,
            metric=metric,
            column=column,
            filters=filters,
            group_by=group_by,
        )
    except ValidationError as e:
        return [{"error": str(e)}]


@mcp.resource("schema://database")
def database_schema() -> str:
    """Full database schema: all tables and their column definitions as JSON."""
    tables = adapter.list_tables()
    schema = {}
    for table in tables:
        schema[table] = adapter.get_table_schema(table)
    return json.dumps(schema, indent=2)


@mcp.resource("schema://table/{table_name}")
def table_schema(table_name: str) -> str:
    """Schema for a single table as JSON. URI: schema://table/{table_name}"""
    try:
        columns = adapter.get_table_schema(table_name)
        return json.dumps({"table": table_name, "columns": columns}, indent=2)
    except ValidationError as e:
        return json.dumps({"error": str(e)})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="SQLite Lab MCP Server")
    parser.add_argument("--transport", default="stdio", choices=["stdio", "http", "sse"],
                        help="Transport mode (default: stdio)")
    parser.add_argument("--port", type=int, default=8000, help="Port for HTTP/SSE (default: 8000)")
    parser.add_argument("--host", default="127.0.0.1", help="Host for HTTP/SSE (default: 127.0.0.1)")
    args = parser.parse_args()

    if args.transport == "stdio":
        mcp.run(transport="stdio")
    else:
        print(f"\n{'='*55}")
        print(f"  SQLite Lab MCP Server — {args.transport.upper()} mode")
        print(f"  URL : http://{args.host}:{args.port}/mcp")
        print("\n  Bearer token (copy into Inspector → Authentication):")
        print(f"\n  {_access_token}")
        print(f"{'='*55}\n")
        mcp.run(transport=args.transport, host=args.host, port=args.port)
