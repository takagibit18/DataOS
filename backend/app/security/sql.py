from __future__ import annotations

import re


class UnsafeQueryError(ValueError):
    """Raised when SQL is outside the read-only semantic-query subset."""


ALLOWED_TABLES = frozenset(
    {
        "contracts",
        "departments",
        "documents",
        "document_chunks",
        "entity_aliases",
        "evaluations",
        "metric_definitions",
        "payments",
        "procurement_projects",
        "product_services",
        "project_supplier",
        "supplier_product",
        "suppliers",
    }
)

_FORBIDDEN_KEYWORDS = re.compile(
    r"\b(?:alter|analyze|attach|begin|commit|create|delete|detach|drop|execute|insert|"
    r"load|pragma|reindex|release|replace|rollback|savepoint|truncate|update|vacuum)\b",
    re.IGNORECASE,
)
_FORBIDDEN_FUNCTIONS = re.compile(
    r"\b(?:load_extension|readfile|writefile)\s*\(", re.IGNORECASE
)
_TABLE_REFERENCE = re.compile(r"\b(?:from|join)\s+([a-z_][a-z0-9_]*)", re.IGNORECASE)


def audit_select(sql: str) -> None:
    """Fail closed unless *sql* is one parameterized, whitelisted SELECT."""

    normalized = sql.strip()
    if not re.match(r"^select\b", normalized, flags=re.IGNORECASE):
        raise UnsafeQueryError("only SELECT statements are allowed")
    if ";" in normalized:
        raise UnsafeQueryError("multiple or terminated SQL statements are not allowed")
    if "--" in normalized or "/*" in normalized or "*/" in normalized:
        raise UnsafeQueryError("SQL comments are not allowed")
    if _FORBIDDEN_KEYWORDS.search(normalized):
        raise UnsafeQueryError("statement contains a forbidden SQL keyword")
    if _FORBIDDEN_FUNCTIONS.search(normalized):
        raise UnsafeQueryError("statement contains a forbidden SQL function")

    referenced_tables = {match.casefold() for match in _TABLE_REFERENCE.findall(normalized)}
    unknown_tables = referenced_tables - ALLOWED_TABLES
    if unknown_tables:
        names = ", ".join(sorted(unknown_tables))
        raise UnsafeQueryError(f"query references non-whitelisted table(s): {names}")
