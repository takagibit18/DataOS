from __future__ import annotations

from fastapi import APIRouter
from sqlalchemy import text

from app.api.dependencies import ServicesDep
from app.domain.contracts import QueryMode
from app.security.files import ALLOWED_MIME_TYPES

router = APIRouter(tags=["system"])


@router.get("/health")
def health(services: ServicesDep) -> dict[str, str]:
    with services.database.engine.connect() as connection:
        connection.execute(text("SELECT 1"))
    return {"status": "ok", "mode": services.settings.mode.value}


@router.get("/capabilities")
def capabilities(services: ServicesDep) -> dict[str, object]:
    return {
        "mode": services.settings.mode.value,
        "query_modes": [mode.value for mode in QueryMode],
        "file_types": sorted(extension.removeprefix(".") for extension in ALLOWED_MIME_TYPES),
        "retrieval_strategies": ["bm25", "vector", "hybrid"],
        "providers": {
            "semantic_parser": "local-rules",
            "embedding": "sha256-hash-vector",
            "answer": "extractive",
        },
        "limits": {
            "upload_bytes": services.settings.max_upload_bytes,
            "result_rows": services.settings.max_result_rows,
            "retrieval_top_k": services.settings.retrieval_top_k,
        },
    }
