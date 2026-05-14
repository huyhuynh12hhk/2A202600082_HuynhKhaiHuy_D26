"""Start the MCP server in HTTP mode and write the token to a file for tooling."""
import sys, os, json
sys.path.insert(0, os.path.dirname(__file__))

from fastmcp import FastMCP
from fastmcp.server.auth import JWTVerifier
from fastmcp.server.auth.providers.jwt import RSAKeyPair
from db import SQLiteAdapter, ValidationError
from init_db import create_database
from typing import Optional

DB_PATH = os.path.join(os.path.dirname(__file__), "lab.db")
create_database(DB_PATH)
adapter = SQLiteAdapter(DB_PATH)

HOST = "127.0.0.1"
PORT = 8000

key_pair = RSAKeyPair.generate()
access_token = key_pair.create_token(audience="sqlite-lab")
auth = JWTVerifier(public_key=key_pair.public_key, audience="sqlite-lab")

# Write token to file so other processes can read it
token_file = os.path.join(os.path.dirname(__file__), ".token")
with open(token_file, "w") as f:
    json.dump({"token": access_token, "url": f"http://{HOST}:{PORT}/mcp"}, f)

print(f"Token saved to: {token_file}", flush=True)
print(f"Server URL: http://{HOST}:{PORT}/mcp", flush=True)

mcp = FastMCP("SQLite Lab MCP Server", auth=auth)

@mcp.tool(name="search")
def search(table: str, filters: Optional[dict] = None, columns: Optional[list] = None,
           limit: int = 20, offset: int = 0, order_by: Optional[str] = None,
           descending: bool = False) -> dict:
    """Search rows in a database table with optional filters, column selection, ordering, and pagination."""
    try:
        return adapter.search(table=table, columns=columns, filters=filters,
                              limit=limit, offset=offset, order_by=order_by, descending=descending)
    except ValidationError as e:
        return {"error": str(e)}

@mcp.tool(name="insert")
def insert(table: str, values: dict) -> dict:
    """Insert a new row into a database table."""
    try:
        return adapter.insert(table=table, values=values)
    except ValidationError as e:
        return {"error": str(e)}

@mcp.tool(name="aggregate")
def aggregate(table: str, metric: str, column: Optional[str] = None,
              filters: Optional[dict] = None, group_by: Optional[str] = None) -> list:
    """Run an aggregate query (count, avg, sum, min, max) on a table column."""
    try:
        return adapter.aggregate(table=table, metric=metric, column=column,
                                 filters=filters, group_by=group_by)
    except ValidationError as e:
        return [{"error": str(e)}]

@mcp.resource("schema://database")
def database_schema() -> str:
    """Full database schema as JSON."""
    import json
    tables = adapter.list_tables()
    return json.dumps({t: adapter.get_table_schema(t) for t in tables}, indent=2)

@mcp.resource("schema://table/{table_name}")
def table_schema(table_name: str) -> str:
    """Schema for a single table."""
    import json
    try:
        return json.dumps({"table": table_name, "columns": adapter.get_table_schema(table_name)}, indent=2)
    except ValidationError as e:
        return json.dumps({"error": str(e)})

mcp.run(transport="http", host=HOST, port=PORT)
