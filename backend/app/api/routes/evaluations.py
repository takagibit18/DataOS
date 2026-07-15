from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter

from app.api.dependencies import ServicesDep
from app.api.schemas import EvaluationRunRequest
from app.core.config import PROJECT_ROOT
from app.evaluation.report import write_evaluation
from app.evaluation.runner import EvaluationRun, EvaluationRunner

router = APIRouter(tags=["evaluation"])


@router.post("/evaluations", response_model=EvaluationRun, status_code=201)
def run_evaluation(
    payload: EvaluationRunRequest,
    services: ServicesDep,
) -> EvaluationRun:
    run = EvaluationRunner.from_repository(PROJECT_ROOT).run(payload.strategy)
    write_evaluation(
        run,
        services.settings.artifact_dir / "eval" / f"{payload.strategy}.json",
    )
    return run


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
