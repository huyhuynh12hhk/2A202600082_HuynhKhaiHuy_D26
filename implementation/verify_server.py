"""Standalone verification script — tests the database layer directly, no MCP transport needed."""
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(__file__))

from init_db import create_database
from db import SQLiteAdapter, ValidationError

PASS = "\033[92mPASS\033[0m"
FAIL = "\033[91mFAIL\033[0m"
results = []


def check(label: str, passed: bool, detail: str = ""):
    status = PASS if passed else FAIL
    print(f"  [{status}] {label}" + (f" — {detail}" if detail else ""))
    results.append(passed)


def run_all():
    db_file = tempfile.mktemp(suffix=".db")
    create_database(db_file)
    db = SQLiteAdapter(db_file)

    print("\n=== Database Layer Verification ===\n")

    # list_tables
    print("1. list_tables")
    tables = db.list_tables()
    check("returns 3 tables", len(tables) == 3)
    check("includes 'students'", "students" in tables)
    check("includes 'enrollments'", "enrollments" in tables)

    # get_table_schema
    print("\n2. get_table_schema")
    schema = db.get_table_schema("students")
    col_names = [c["name"] for c in schema]
    check("students has 'id' column", "id" in col_names)
    check("students has 'cohort' column", "cohort" in col_names)

    # search — basic
    print("\n3. search — basic")
    result = db.search("students")
    check("returns rows", result["count"] > 0, f"got {result['count']} rows")
    check("result has 'rows' key", "rows" in result)

    # search — with filter
    print("\n4. search — with filter (cohort eq A1)")
    result = db.search("students", filters={"cohort": {"eq": "A1"}})
    check("all rows have cohort A1", all(r["cohort"] == "A1" for r in result["rows"]))

    # search — with ordering and limit
    print("\n5. search — ordering and pagination")
    result = db.search("students", order_by="name", limit=2, offset=0)
    check("respects limit=2", result["count"] <= 2)

    # search — invalid table
    print("\n6. search — invalid table name")
    try:
        db.search("nonexistent_table")
        check("raises ValidationError", False, "no error raised")
    except ValidationError as e:
        check("raises ValidationError", True, str(e))

    # search — invalid column in filter
    print("\n7. search — invalid column in filter")
    try:
        db.search("students", filters={"hack_col": {"eq": "x"}})
        check("raises ValidationError", False, "no error raised")
    except ValidationError as e:
        check("raises ValidationError", True, str(e))

    # search — invalid operator
    print("\n8. search — invalid operator")
    try:
        db.search("students", filters={"name": {"DROP": "x"}})
        check("raises ValidationError", False, "no error raised")
    except ValidationError as e:
        check("raises ValidationError", True, str(e))

    # insert — valid
    print("\n9. insert — valid row")
    result = db.insert("students", {"name": "Test User", "email": "test@example.com", "cohort": "A3"})
    check("returns id", "id" in result and result["id"] is not None)
    check("returns inserted dict", result["inserted"]["name"] == "Test User")

    # insert — unknown column
    print("\n10. insert — unknown column")
    try:
        db.insert("students", {"fake_column": "value"})
        check("raises ValidationError", False, "no error raised")
    except ValidationError as e:
        check("raises ValidationError", True, str(e))

    # insert — empty values
    print("\n11. insert — empty values")
    try:
        db.insert("students", {})
        check("raises ValidationError", False, "no error raised")
    except ValidationError as e:
        check("raises ValidationError", True, str(e))

    # aggregate — count
    print("\n12. aggregate — count")
    rows = db.aggregate("students", "count")
    check("returns list", isinstance(rows, list))
    check("count value > 0", rows[0]["value"] > 0, f"count={rows[0]['value']}")

    # aggregate — avg with group_by
    print("\n13. aggregate — avg score group by course_id")
    rows = db.aggregate("enrollments", "avg", column="score", group_by="course_id")
    check("returns multiple groups", len(rows) >= 1)
    check("each row has 'value'", all("value" in r for r in rows))
    check("each row has 'course_id'", all("course_id" in r for r in rows))

    # aggregate — invalid metric
    print("\n14. aggregate — invalid metric")
    try:
        db.aggregate("students", "DROP")
        check("raises ValidationError", False, "no error raised")
    except ValidationError as e:
        check("raises ValidationError", True, str(e))

    # schema via adapter
    print("\n15. schema data integrity")
    for tbl in ["students", "courses", "enrollments"]:
        cols = db.get_table_schema(tbl)
        check(f"'{tbl}' has columns", len(cols) > 0, f"{len(cols)} columns")

    # cleanup
    try:
        os.remove(db_file)
    except OSError:
        pass

    passed = sum(results)
    total = len(results)
    print(f"\n{'=' * 38}")
    print(f"  Results: {passed}/{total} passed")
    if passed == total:
        print(f"  {PASS} All checks passed!")
    else:
        print(f"  {FAIL} {total - passed} check(s) failed.")
    print(f"{'=' * 38}\n")
    sys.exit(0 if passed == total else 1)


if __name__ == "__main__":
    run_all()
