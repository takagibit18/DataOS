from __future__ import annotations

import pytest

from app.security.sql import UnsafeQueryError, audit_select


@pytest.mark.parametrize(
    "sql",
    [
        "DROP TABLE suppliers",
        "DELETE FROM suppliers",
        "UPDATE suppliers SET status='x'",
        "SELECT 1; SELECT 2",
        "SELECT * FROM suppliers -- bypass",
        "ATTACH DATABASE 'x' AS x",
        "PRAGMA table_info(suppliers)",
        "SELECT load_extension('evil')",
        "SELECT * FROM secret_table",
    ],
)
def test_sql_auditor_rejects_unsafe_text(sql: str) -> None:
    with pytest.raises(UnsafeQueryError):
        audit_select(sql)


def test_sql_auditor_accepts_parameterized_whitelisted_select() -> None:
    sql = (
        "SELECT s.canonical_name, AVG(e.technical_score) AS technical_score "
        "FROM evaluations e JOIN suppliers s ON e.supplier_id = s.id "
        "WHERE e.evaluation_date >= :start_date GROUP BY s.canonical_name LIMIT :limit"
    )

    audit_select(sql)
