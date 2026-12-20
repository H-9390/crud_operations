"""Checks that our SQL works on SQL Server without needing a SQL Server connection.

The tests compile statements with SQLAlchemy's SQL Server dialect and inspect the SQL text.
"""
from sqlalchemy.dialects import mssql
from sqlalchemy.schema import CreateIndex, CreateTable

from app.database import Base
from app.models import Candidate
from app.services.candidate_service import CandidateFilters, search_candidates


class RecordingSession:
    """Stands in for a database session and records every statement it is asked to run."""

    def __init__(self):
        self.statements = []

    def _record(self, stmt):
        dialect = mssql.dialect()
        dialect.server_version_info = (16, 0, 0)  # SQL Server 2022; a real connection sets this
        self.statements.append(str(stmt.compile(dialect=dialect)))

    def scalar(self, stmt):
        self._record(stmt)
        return 0

    def scalars(self, stmt):
        self._record(stmt)
        return type("R", (), {"all": lambda self: []})()

    def execute(self, stmt):
        self._record(stmt)
        return type("R", (), {"all": lambda self: []})()


def run_search(**kwargs):
    db = RecordingSession()
    sort_by = kwargs.pop("sort_by", None)
    search_candidates(db, CandidateFilters(**kwargs), sort_by=sort_by)
    return "\n".join(db.statements)


def test_no_nulls_last_keyword_in_sql_server_queries():
    for sort_by in ("experience", "name"):
        sql = run_search(sort_by=sort_by)
        assert "NULLS LAST" not in sql.upper()
        assert "CASE WHEN" in sql.upper()


def test_pagination_has_order_by_and_sql_server_paging():
    sql = run_search(skills=["C#"], keywords=["angular"]).upper()
    # SQL Server paging needs ORDER BY. SQLAlchemy emits OFFSET/FETCH on a live 2012+ server
    # and ROW_NUMBER() when it cannot detect the version (as in this offline compile).
    assert "ORDER BY" in sql
    assert "FETCH" in sql or "ROW_NUMBER" in sql


def test_email_unique_index_is_filtered_for_sql_server():
    index = next(i for i in Candidate.__table__.indexes if i.name == "uq_candidates_email")
    sql = str(CreateIndex(index).compile(dialect=mssql.dialect()))
    assert "UNIQUE" in sql and "WHERE email IS NOT NULL" in sql


def test_every_table_compiles_for_sql_server():
    for table in Base.metadata.sorted_tables:
        assert "CREATE TABLE" in str(CreateTable(table).compile(dialect=mssql.dialect()))
