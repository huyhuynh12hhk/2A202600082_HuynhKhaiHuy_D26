# Lab: Build a Database MCP Server with FastMCP and SQLite

## Setup & Demo

### Prerequisites
- FastMCP and pytest installed:

```bash
pip install -r requirements.txt
```

### Mode A — stdio (default, for Claude Code)

```bash
python implementation/mcp_server.py
```

The server auto-initializes `lab.db` on first run.

### Mode B — HTTP with JWT Auth (bonus, for Inspector demo)

```bash
python implementation/start_http.py
```

On startup the terminal prints:

```
Server URL: http://127.0.0.1:8000/mcp
Token saved to: implementation/.token
```

**Get the JWT token** — run this in a second terminal:

```bash
# Windows
type implementation\.token

# Or read just the Bearer string directly
python -c "import json; d=json.load(open('implementation/.token')); print('Bearer ' + d['token'])"
```

Copy the full `Bearer eyJ...` string — you need it to connect Inspector.

### Run the Verification Script

```bash
python implementation/verify_server.py
```

Expected output: `Results: 25/25 passed`

### Run Automated Tests

```bash
python -m pytest implementation/tests/test_server.py -v
```

Expected: 28 tests pass.

### MCP Inspector — stdio mode

```bash
npx @modelcontextprotocol/inspector python implementation/mcp_server.py
```

### MCP Inspector — HTTP + JWT Auth mode

1. Start the HTTP server (Mode B above) and copy the printed JWT token
2. In a second terminal: `npx @modelcontextprotocol/inspector`
3. Open the printed Inspector URL in your browser
4. Set **Transport Type** → `Streamable HTTP`
5. Set **URL** → `http://127.0.0.1:8000/mcp`
6. Click **Authentication** → enable the toggle → set **Header Value** to `Bearer <your-token>`
7. Click **Connect** → status shows `Connected`
8. Click **Tools** → **List Tools** → see `search`, `insert`, `aggregate`
9. Click **Resources** → **List Resources** → see `schema://database`

> The JWT token expires after 1 hour and regenerates every server restart.
> To test auth rejection: connect without the Bearer token — server returns 401 Unauthorized.

### Claude Code Client

The `.mcp.json` at the project root auto-configures Claude Code. Open this folder in Claude Code and the `sqlite-lab` server connects automatically via stdio.

To verify:
```bash
claude mcp list
```

### Demo Scenarios

```
# Search all A1 students
search(table="students", filters={"cohort": {"eq": "A1"}})

# Insert a new student
insert(table="students", values={"name": "Test", "email": "t@t.com", "cohort": "A1"})

# Average score per course
aggregate(table="enrollments", metric="avg", column="score", group_by="course_id")

# Full schema resource
@sqlite-lab:schema://database

# Single table schema
@sqlite-lab:schema://table/students

# Error demo — invalid table (shows validation)
search(table="hackers")
```

---

## Goal

Build a Model Context Protocol (MCP) server using FastMCP that exposes a small database through:

- `search`
- `insert`
- `aggregate`

You must also expose the database schema as an MCP resource, test the server with Inspector or equivalent tooling, and show the server working from at least one MCP client.

## Learning Outcomes

By the end of this lab, students should be able to:

- explain what MCP tools and resources are
- build a FastMCP server in Python
- connect FastMCP to a SQLite database
- safely validate database requests before executing SQL
- expose dynamic schema context through `@mcp.resource(...)`
- test tool schemas, normal calls, and error responses
- connect the server to an MCP client such as Claude Code, Codex, or Gemini CLI

## Required Features

### Part 1: MCP Server

Implement a FastMCP server that exposes exactly these tool categories:

1. `search`
2. `insert`
3. `aggregate`

Your server may use SQLite for the main implementation. If you want to support PostgreSQL too, design the code so the database layer can be swapped later.

### Part 2: Resource

Expose database schema information as MCP resources:

- one resource for the full database schema
- one dynamic resource template for a single table schema

Suggested URIs:

- `schema://database`
- `schema://table/{table_name}`

### Part 3: Validation and Error Handling

Your tools must reject unsafe or invalid requests:

- unknown table names
- unknown column names
- unsupported filter operators
- invalid aggregate requests
- empty inserts

Do not build SQL by blindly concatenating raw user input.

### Part 4: Testing and Verification

Verify all of the following:

1. the server starts correctly
2. the three tools are discoverable
3. the schema resource is discoverable
4. valid tool calls return useful results
5. invalid tool calls return clear errors
6. at least one MCP client can connect and use the server

### Part 5: Demo Deliverables

Prepare:

- GitHub repository
- setup instructions
- tool descriptions
- testing steps
- at least one client configuration example
- short demo video, around 2 minutes

Inspector screenshots are recommended if you use MCP Inspector.

## Suggested Project Structure

```text
implementation/
  db.py
  init_db.py
  mcp_server.py
  verify_server.py
  tests/
    test_server.py
```

## Recommended Data Model

Use a small relational dataset so `search`, `insert`, and `aggregate` are easy to demo. Example:

- `students`
- `courses`
- `enrollments`

## Example Tasks to Demonstrate

- search all students in cohort `A1`
- insert a new student
- count rows in a table
- compute average score by cohort
- read the full schema resource
- read `schema://table/students`
- show an invalid request, such as searching a missing table

## FastMCP and Inspector References

- FastMCP quickstart: https://gofastmcp.com/v2/getting-started/quickstart
- FastMCP resources: https://gofastmcp.com/v2/servers/resources
- MCP Inspector: https://modelcontextprotocol.io/docs/tools/inspector

## Client Setup Notes

### Claude Code

Anthropic documents local JSON config and `claude mcp add` flows here:

- https://code.claude.com/docs/en/mcp

Claude Code supports MCP resources via `@server:resource-uri` references and supports environment variable expansion in `.mcp.json`.

### Codex

OpenAI documents Codex MCP setup here:

- https://developers.openai.com/learn/docs-mcp

Codex supports MCP server configuration through the CLI and `~/.codex/config.toml`.

### Gemini CLI

Gemini CLI has a built-in MCP manager. In the verified local workflow, the simplest path is:

```bash
gemini mcp add sqlite-lab /ABSOLUTE/PATH/TO/python /ABSOLUTE/PATH/TO/implementation/mcp_server.py --description "SQLite lab FastMCP server" --timeout 10000
gemini mcp list
```

Gemini CLI also documents configuration details here:

- https://github.com/google-gemini/gemini-cli/blob/main/docs/reference/configuration.md

Expected outcome:

- the server appears as `Connected`
- Gemini can discover `search`, `insert`, and `aggregate`
- a headless smoke test works with `gemini --allowed-mcp-server-names sqlite-lab --yolo -p "..."`

### Antigravity

Antigravity commonly uses an `mcp_config.json` file with a shape similar to Gemini CLI. Verify the current product behavior in your installed version before grading against exact UI steps.

## Deliverable Checklist

- working FastMCP server
- SQLite database and seed data
- `search`, `insert`, `aggregate` tools
- schema resource and schema resource template
- verification steps
- automated tests or repeatable verification script
- client configuration example
- README with setup and demo steps
- Inspector startup command or helper script
- at least one verified Gemini CLI or Claude/Codex client test

## Bonus

Optional bonus:

- add authentication for SSE or HTTP transport
- support both SQLite and PostgreSQL with the same MCP surface
- add richer output annotations or pagination