from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter

from app.api.dependencies import ServicesDep

router = APIRouter(tags=["evaluation"])


@router.get("/evaluations")
def list_evaluations(services: ServicesDep) -> dict[str, list[dict[str, Any]]]:
    eval_dir = services.settings.artifact_dir / "eval"
    if not eval_dir.exists():
        return {"items": []}
    items: list[dict[str, Any]] = []
    for path in sorted(eval_dir.glob("*.json")):
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        items.append(
            {
                "file_name": path.name,
                "strategy": payload.get("strategy"),
                "aggregate": payload.get("aggregate", {}),
                "dataset_hash": payload.get("dataset_hash"),
            }
        )
    return {"items": items}
