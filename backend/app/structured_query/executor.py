from __future__ import annotations

import time
from typing import Any

from sqlalchemy import Engine, text
from sqlalchemy.exc import DBAPIError

from app.domain.contracts import StructuredResult
from app.security.sql import audit_select
from app.structured_query.compiler import CompiledQuery


class QueryExecutionError(RuntimeError):
    """Raised when a read-only query times out or cannot be executed."""


class ReadOnlyExecutor:
    def __init__(
        self,
        engine: Engine,
        *,
        max_rows: int = 500,
        timeout_ms: int = 3000,
    ) -> None:
        self.engine = engine
        self.max_rows = max_rows
        self.timeout_ms = timeout_ms

    def execute(self, compiled: CompiledQuery) -> StructuredResult:
        audit_select(compiled.sql)
        started = time.perf_counter()
        deadline = started + self.timeout_ms / 1000

        def progress_handler() -> int:
            return int(time.perf_counter() > deadline)

        try:
            with self.engine.connect() as connection:
                driver_connection: Any = connection.connection.driver_connection
                if self.engine.dialect.name == "sqlite":
                    connection.exec_driver_sql("PRAGMA query_only = ON")
                    driver_connection.set_progress_handler(progress_handler, 1000)
                try:
                    result = connection.execute(text(compiled.sql), compiled.params)
                    raw_rows = result.mappings().fetchmany(self.max_rows + 1)
                finally:
                    if self.engine.dialect.name == "sqlite":
                        driver_connection.set_progress_handler(None, 0)
                        connection.rollback()
                        driver_connection.execute("PRAGMA query_only = OFF")
        except DBAPIError as error:
            raise QueryExecutionError("read-only query failed or exceeded its timeout") from error

        truncated = len(raw_rows) > self.max_rows
        rows = [dict(row) for row in raw_rows[: self.max_rows]]
        execution_ms = (time.perf_counter() - started) * 1000
        summary = f"返回 {len(rows)} 行"
        if truncated:
            summary += f"，结果已按安全上限 {self.max_rows} 行截断"
        return StructuredResult(
            columns=list(compiled.columns),
            rows=rows,
            summary=summary,
            execution_ms=execution_ms,
        )
