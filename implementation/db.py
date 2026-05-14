import sqlite3
from typing import Any

ALLOWED_OPERATORS = {
    "eq": "=",
    "ne": "!=",
    "lt": "<",
    "lte": "<=",
    "gt": ">",
    "gte": ">=",
    "like": "LIKE",
}

ALLOWED_METRICS = {"count", "avg", "sum", "min", "max"}


class ValidationError(Exception):
    """Raised when a request cannot be safely executed."""


class SQLiteAdapter:
    def __init__(self, db_path: str):
        self.db_path = db_path

    def connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def list_tables(self) -> list[str]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            ).fetchall()
        return [row["name"] for row in rows]

    def get_table_schema(self, table: str) -> list[dict]:
        self._validate_identifier(table, self.list_tables())
        with self.connect() as conn:
            rows = conn.execute(f"PRAGMA table_info({table})").fetchall()
        return [
            {
                "cid": r["cid"],
                "name": r["name"],
                "type": r["type"],
                "notnull": bool(r["notnull"]),
                "default": r["dflt_value"],
                "pk": bool(r["pk"]),
            }
            for r in rows
        ]

    def _validate_identifier(self, name: str, allowed: list[str]) -> None:
        if name not in allowed:
            raise ValidationError(
                f"Unknown identifier '{name}'. Allowed: {sorted(allowed)}"
            )

    def _column_names(self, table: str) -> list[str]:
        return [col["name"] for col in self.get_table_schema(table)]

    def _build_where(
        self, filters: dict | None, columns: list[str]
    ) -> tuple[str, list[Any]]:
        if not filters:
            return "", []

        clauses, params = [], []
        for col, condition in filters.items():
            self._validate_identifier(col, columns)
            if not isinstance(condition, dict):
                # shorthand: {"col": value} → eq
                clauses.append(f"{col} = ?")
                params.append(condition)
                continue
            for op, val in condition.items():
                if op not in ALLOWED_OPERATORS:
                    raise ValidationError(
                        f"Unsupported operator '{op}'. Allowed: {sorted(ALLOWED_OPERATORS)}"
                    )
                clauses.append(f"{col} {ALLOWED_OPERATORS[op]} ?")
                params.append(val)

        return "WHERE " + " AND ".join(clauses), params

    def search(
        self,
        table: str,
        columns: list[str] | None = None,
        filters: dict | None = None,
        limit: int = 20,
        offset: int = 0,
        order_by: str | None = None,
        descending: bool = False,
    ) -> dict:
        tables = self.list_tables()
        self._validate_identifier(table, tables)
        all_cols = self._column_names(table)

        if columns:
            for col in columns:
                self._validate_identifier(col, all_cols)
            select_clause = ", ".join(columns)
        else:
            select_clause = "*"

        where_sql, params = self._build_where(filters, all_cols)

        order_sql = ""
        if order_by:
            self._validate_identifier(order_by, all_cols)
            direction = "DESC" if descending else "ASC"
            order_sql = f"ORDER BY {order_by} {direction}"

        sql = f"SELECT {select_clause} FROM {table} {where_sql} {order_sql} LIMIT ? OFFSET ?"
        params.extend([limit, offset])

        with self.connect() as conn:
            rows = conn.execute(sql, params).fetchall()

        return {
            "table": table,
            "rows": [dict(row) for row in rows],
            "count": len(rows),
            "limit": limit,
            "offset": offset,
        }

    def insert(self, table: str, values: dict) -> dict:
        tables = self.list_tables()
        self._validate_identifier(table, tables)

        if not values:
            raise ValidationError("'values' must not be empty.")

        all_cols = self._column_names(table)
        for col in values:
            self._validate_identifier(col, all_cols)

        cols = list(values.keys())
        placeholders = ", ".join("?" * len(cols))
        col_clause = ", ".join(cols)
        sql = f"INSERT INTO {table} ({col_clause}) VALUES ({placeholders})"

        with self.connect() as conn:
            cursor = conn.execute(sql, list(values.values()))
            conn.commit()
            inserted_id = cursor.lastrowid

        return {"table": table, "id": inserted_id, "inserted": values}

    def aggregate(
        self,
        table: str,
        metric: str,
        column: str | None = None,
        filters: dict | None = None,
        group_by: str | None = None,
    ) -> list[dict]:
        metric_lower = metric.lower()
        if metric_lower not in ALLOWED_METRICS:
            raise ValidationError(
                f"Unsupported metric '{metric}'. Allowed: {sorted(ALLOWED_METRICS)}"
            )

        tables = self.list_tables()
        self._validate_identifier(table, tables)
        all_cols = self._column_names(table)

        if metric_lower == "count":
            agg_expr = "COUNT(*)"
        else:
            if not column:
                raise ValidationError(f"'column' is required for metric '{metric}'.")
            self._validate_identifier(column, all_cols)
            agg_expr = f"{metric_lower.upper()}({column})"

        where_sql, params = self._build_where(filters, all_cols)

        group_sql = ""
        if group_by:
            self._validate_identifier(group_by, all_cols)
            group_sql = f"GROUP BY {group_by}"
            select_clause = f"{group_by}, {agg_expr} AS value"
        else:
            select_clause = f"{agg_expr} AS value"

        sql = f"SELECT {select_clause} FROM {table} {where_sql} {group_sql}"

        with self.connect() as conn:
            rows = conn.execute(sql, params).fetchall()

        return [dict(row) for row in rows]
