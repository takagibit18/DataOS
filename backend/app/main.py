from __future__ import annotations

import logging
import re
import time
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from uuid import uuid4

from fastapi import FastAPI, Request, Response
from sqlalchemy import func, select

from app.api.dependencies import AppServices
from app.api.errors import register_error_handlers
from app.api.routes import documents, entities, evaluations, health, ingestions, queries
from app.core.config import PROJECT_ROOT, Settings, get_settings
from app.core.database import Database
from app.domain.models import Base, Supplier
from app.normalization.rules import RuleCatalog
from app.retrieval.service import RetrievalConfig
from app.semantic_layer.catalog import SemanticCatalog
from app.storage.seed import seed_business_data

logger = logging.getLogger("dataos.api")
_TRACE_ID = re.compile(r"^[a-zA-Z0-9_-]{8,64}$")


def create_app(settings: Settings | None = None) -> FastAPI:
    resolved = settings or get_settings()
    resolved.data_dir.mkdir(parents=True, exist_ok=True)
    resolved.artifact_dir.mkdir(parents=True, exist_ok=True)
    database = Database(resolved.database_url)
    Base.metadata.create_all(database.engine)
    with database.session() as session:
        if (session.scalar(select(func.count(Supplier.id))) or 0) == 0:
            seed_business_data(session)

    services = AppServices(
        settings=resolved,
        database=database,
        semantic_catalog=SemanticCatalog.from_yaml(PROJECT_ROOT / "configs" / "semantic_layer.yml"),
        normalization_catalog=RuleCatalog.from_yaml(PROJECT_ROOT / "configs" / "normalization.yml"),
        retrieval_config=RetrievalConfig.from_yaml(PROJECT_ROOT / "configs" / "retrieval.yml"),
    )

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        yield
        database.dispose()

    app = FastAPI(
        title=resolved.app_name,
        version="0.1.0",
        description="企业多源数据语义治理与可追溯智能问数 API",
        lifespan=lifespan,
    )
    app.state.services = services
    register_error_handlers(app)

    @app.middleware("http")
    async def trace_requests(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        incoming = request.headers.get("x-trace-id", "")
        trace_id = incoming if _TRACE_ID.fullmatch(incoming) else uuid4().hex
        request.state.trace_id = trace_id
        started = time.perf_counter()
        response = await call_next(request)
        response.headers["x-trace-id"] = trace_id
        logger.info(
            "request_complete method=%s path=%s status=%s duration_ms=%.3f trace_id=%s",
            request.method,
            request.url.path,
            response.status_code,
            (time.perf_counter() - started) * 1000,
            trace_id,
        )
        return response

    for route_module in (health, ingestions, documents, entities, queries, evaluations):
        app.include_router(route_module.router, prefix=resolved.api_prefix)
    return app


app = create_app()
