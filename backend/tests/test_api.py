from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


@pytest.fixture
def client(tmp_path: Path):
    settings = Settings(
        _env_file=None,
        database_url=f"sqlite+pysqlite:///{(tmp_path / 'api.db').as_posix()}",
        data_dir=tmp_path / "data",
        artifact_dir=tmp_path / "artifacts",
        max_upload_bytes=1024 * 1024,
    )
    with TestClient(create_app(settings)) as test_client:
        yield test_client


def _upload_risk_document(client: TestClient) -> dict:
    response = client.post(
        "/api/v1/ingestions",
        files={
            "file": (
                "stellar-risk.md",
                "# 测试结论\n星海数科旧版驱动存在兼容性风险，可能影响交付。".encode(),
                "text/markdown",
            )
        },
        data={
            "supplier_name": "Stellar Data",
            "document_type": "TEST_REPORT",
            "document_version": "2.0",
            "access_tags": "procurement,risk",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_health_and_capabilities_are_explicit(client: TestClient) -> None:
    health = client.get("/api/v1/health")
    capabilities = client.get("/api/v1/capabilities")

    assert health.status_code == 200
    assert health.json()["status"] == "ok"
    assert capabilities.json()["mode"] == "LOCAL"
    assert set(capabilities.json()["query_modes"]) >= {
        "STRUCTURED",
        "UNSTRUCTURED",
        "HYBRID",
    }
    assert set(capabilities.json()["file_types"]) == {
        "pdf",
        "docx",
        "xlsx",
        "csv",
        "txt",
        "md",
    }


def test_query_endpoint_returns_traceable_contract(client: TestClient) -> None:
    response = client.post(
        "/api/v1/query",
        json={"question": "哪个部门的合同总金额最高？"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["query_mode"] == "STRUCTURED"
    assert body["trace_id"] == response.headers["x-trace-id"]
    assert body["structured_result"]["rows"][0]["department_id"] == "dept-tech"
    assert body["semantic_query_plan"]["metric"] == "contract_amount"
    assert body["generated_sql"].startswith("SELECT")


def test_invalid_upload_has_uniform_error(client: TestClient) -> None:
    response = client.post(
        "/api/v1/ingestions",
        files={"file": ("x.exe", b"MZ", "application/octet-stream")},
    )

    assert response.status_code == 415
    assert set(response.json()["error"]) == {"code", "message", "details", "trace_id"}
    assert response.json()["error"]["trace_id"] == response.headers["x-trace-id"]
    assert "absolute" not in response.text.casefold()


def test_upload_status_document_and_chunk_lineage(client: TestClient) -> None:
    result = _upload_risk_document(client)
    ingestion_id = result["ingestion_id"]
    document_id = result["files"][0]["document_id"]

    assert result["files"][0]["file_name"] == "stellar-risk.md"

    status = client.get(f"/api/v1/ingestions/{ingestion_id}")
    documents = client.get("/api/v1/documents", params={"supplier_id": "supplier-stellar"})
    chunks = client.get(f"/api/v1/documents/{document_id}/chunks")

    assert status.status_code == 200
    assert status.json()["status"] == "COMPLETED"
    assert status.json()["files"][0]["file_name"] == "stellar-risk.md"
    assert status.json()["files"][0]["preview"].startswith("测试结论")
    assert [item["id"] for item in documents.json()["items"]] == [document_id]
    assert documents.json()["items"][0]["file_name"] == "stellar-risk.md"
    assert chunks.json()["items"][0]["source_location"].startswith("section:")
    assert chunks.json()["items"][0]["supplier_id"] == "supplier-stellar"


def test_entities_and_metrics_expose_canonical_governance(client: TestClient) -> None:
    suppliers = client.get("/api/v1/entities", params={"entity_type": "supplier"})
    metrics = client.get("/api/v1/metrics")

    assert suppliers.status_code == 200
    assert len(suppliers.json()["items"]) == 10
    stellar = next(item for item in suppliers.json()["items"] if item["id"] == "supplier-stellar")
    assert "Stellar Data" in stellar["aliases"]
    assert {item["id"] for item in metrics.json()["items"]} >= {
        "overall_score",
        "contract_amount",
        "supplier_count",
    }


def test_rag_endpoint_uses_newly_ingested_document(client: TestClient) -> None:
    _upload_risk_document(client)

    response = client.post(
        "/api/v1/query/rag",
        json={
            "question": "星海数科有哪些兼容性风险？",
            "filters": {"supplier_id": "supplier-stellar"},
            "strategy": "hybrid",
            "top_k": 3,
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["query_mode"] == "UNSTRUCTURED"
    assert "兼容性风险" in body["answer"]
    assert body["citations"][0]["supplier_id"] == "supplier-stellar"


def test_forced_structured_endpoint_rejects_ambiguous_metric(client: TestClient) -> None:
    response = client.post(
        "/api/v1/query/structured",
        json={"question": "各供应商表现怎么样？"},
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "SEMANTIC_PARSE_ERROR"


def test_query_does_not_leave_database_read_only(client: TestClient) -> None:
    query = client.post(
        "/api/v1/query",
        json={"question": "哪个部门的合同总金额最高？"},
    )
    assert query.status_code == 200

    result = _upload_risk_document(client)
    assert result["succeeded_files"] == 1


def test_validation_error_is_uniform_and_traced(client: TestClient) -> None:
    response = client.post("/api/v1/query", json={"question": ""})

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
    assert response.json()["error"]["trace_id"] == response.headers["x-trace-id"]


def test_openapi_covers_documented_endpoint_groups(client: TestClient) -> None:
    paths = set(client.get("/openapi.json").json()["paths"])

    assert {
        "/api/v1/health",
        "/api/v1/capabilities",
        "/api/v1/ingestions",
        "/api/v1/documents",
        "/api/v1/entities",
        "/api/v1/metrics",
        "/api/v1/query",
        "/api/v1/query/structured",
        "/api/v1/query/rag",
        "/api/v1/evaluations",
    } <= paths


def test_evaluations_endpoint_is_stable_before_runs_exist(client: TestClient) -> None:
    response = client.get("/api/v1/evaluations")

    assert response.status_code == 200
    assert response.json() == {"items": []}


def test_evaluation_endpoint_runs_and_persists_real_artifact(client: TestClient) -> None:
    run = client.post("/api/v1/evaluations", json={"strategy": "bm25"})

    assert run.status_code == 201
    assert run.json()["strategy"] == "bm25"
    assert len(run.json()["cases"]) >= 10
    assert run.json()["configuration"]["corpus_chunks"] == 47

    listing = client.get("/api/v1/evaluations")
    assert [item["file_name"] for item in listing.json()["items"]] == ["bm25.json"]
