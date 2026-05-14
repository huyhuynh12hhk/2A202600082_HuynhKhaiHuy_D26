import os
import sys
import pytest
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from init_db import create_database, SCHEMA_SQL, SEED_SQL
from db import SQLiteAdapter, ValidationError


@pytest.fixture
def db(tmp_path):
    db_file = str(tmp_path / "test.db")
    create_database(db_file)
    return SQLiteAdapter(db_file)


# --- list_tables ---

def test_list_tables(db):
    tables = db.list_tables()
    assert set(tables) == {"students", "courses", "enrollments"}


# --- get_table_schema ---

def test_get_table_schema_students(db):
    cols = db.get_table_schema("students")
    names = [c["name"] for c in cols]
    assert "id" in names
    assert "name" in names
    assert "email" in names
    assert "cohort" in names


def test_get_table_schema_invalid_table(db):
    with pytest.raises(ValidationError, match="Unknown identifier"):
        db.get_table_schema("nonexistent")


# --- search ---

def test_search_basic(db):
    result = db.search("students")
    assert result["count"] > 0
    assert "rows" in result
    assert result["table"] == "students"


def test_search_with_filter(db):
    result = db.search("students", filters={"cohort": {"eq": "A1"}})
    assert all(r["cohort"] == "A1" for r in result["rows"])


def test_search_filter_shorthand(db):
    result = db.search("students", filters={"cohort": "A2"})
    assert all(r["cohort"] == "A2" for r in result["rows"])


def test_search_column_selection(db):
    result = db.search("students", columns=["name", "cohort"])
    for row in result["rows"]:
        assert set(row.keys()) == {"name", "cohort"}


def test_search_limit_offset(db):
    first = db.search("students", limit=2, offset=0)
    second = db.search("students", limit=2, offset=2)
    assert first["count"] <= 2
    assert second["count"] <= 2
    if first["count"] > 0 and second["count"] > 0:
        assert first["rows"][0]["id"] != second["rows"][0]["id"]


def test_search_order_by(db):
    result = db.search("students", order_by="name", descending=False)
    names = [r["name"] for r in result["rows"]]
    assert names == sorted(names)


def test_search_invalid_table(db):
    with pytest.raises(ValidationError):
        db.search("hackers")


def test_search_invalid_column_in_filter(db):
    with pytest.raises(ValidationError):
        db.search("students", filters={"bad_col": {"eq": "x"}})


def test_search_invalid_operator(db):
    with pytest.raises(ValidationError):
        db.search("students", filters={"name": {"DROP": "x"}})


def test_search_invalid_selected_column(db):
    with pytest.raises(ValidationError):
        db.search("students", columns=["fake_col"])


def test_search_invalid_order_by(db):
    with pytest.raises(ValidationError):
        db.search("students", order_by="injected_col")


# --- insert ---

def test_insert_and_retrieve(db):
    result = db.insert("students", {"name": "New User", "email": "new@test.com", "cohort": "B1"})
    assert "id" in result
    assert result["id"] is not None
    assert result["inserted"]["name"] == "New User"

    found = db.search("students", filters={"email": {"eq": "new@test.com"}})
    assert found["count"] == 1
    assert found["rows"][0]["cohort"] == "B1"


def test_insert_unknown_column(db):
    with pytest.raises(ValidationError):
        db.insert("students", {"fake_column": "value"})


def test_insert_empty_values(db):
    with pytest.raises(ValidationError, match="empty"):
        db.insert("students", {})


def test_insert_invalid_table(db):
    with pytest.raises(ValidationError):
        db.insert("nonexistent", {"col": "val"})


# --- aggregate ---

def test_aggregate_count(db):
    rows = db.aggregate("students", "count")
    assert len(rows) == 1
    assert rows[0]["value"] > 0


def test_aggregate_avg(db):
    rows = db.aggregate("enrollments", "avg", column="score")
    assert len(rows) == 1
    assert rows[0]["value"] is not None


def test_aggregate_avg_group_by(db):
    rows = db.aggregate("enrollments", "avg", column="score", group_by="course_id")
    assert len(rows) >= 1
    for row in rows:
        assert "value" in row
        assert "course_id" in row


def test_aggregate_sum(db):
    rows = db.aggregate("enrollments", "sum", column="score")
    assert rows[0]["value"] > 0


def test_aggregate_min_max(db):
    min_rows = db.aggregate("enrollments", "min", column="score")
    max_rows = db.aggregate("enrollments", "max", column="score")
    assert min_rows[0]["value"] <= max_rows[0]["value"]


def test_aggregate_with_filter(db):
    all_rows = db.aggregate("enrollments", "count")
    filtered = db.aggregate("enrollments", "count", filters={"course_id": {"eq": 1}})
    assert filtered[0]["value"] <= all_rows[0]["value"]


def test_aggregate_invalid_metric(db):
    with pytest.raises(ValidationError, match="Unsupported metric"):
        db.aggregate("students", "DROP")


def test_aggregate_invalid_table(db):
    with pytest.raises(ValidationError):
        db.aggregate("nonexistent", "count")


def test_aggregate_missing_column_for_avg(db):
    with pytest.raises(ValidationError, match="column"):
        db.aggregate("enrollments", "avg")


def test_aggregate_invalid_group_by(db):
    with pytest.raises(ValidationError):
        db.aggregate("enrollments", "count", group_by="injected")
