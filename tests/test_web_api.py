import pytest
from fastapi.testclient import TestClient
from src.web.app import app

client = TestClient(app)

def test_health_check():
    response = client.get("/api/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert "chunks_indexed" in data

def test_get_documents():
    response = client.get("/api/documents")
    assert response.status_code == 200
    data = response.json()
    assert "documents" in data
    assert "total_chunks" in data
    assert data["total_chunks"] >= 0

def test_query_rag_valid():
    response = client.post("/api/query", json={
        "query": "What encryption standard is required for customer PII data at rest?",
        "top_k_hybrid": 5,
        "top_n_rerank": 2
    })
    assert response.status_code == 200
    data = response.json()
    assert "answer" in data
    assert "citation_report" in data
    assert len(data["reranked_chunks"]) <= 2
    assert data["citation_report"]["is_grounded"] is True

def test_query_rag_empty():
    response = client.post("/api/query", json={"query": ""})
    assert response.status_code == 400

def test_document_ingest_and_delete():
    # Ingest document
    doc_name = "test_policy_doc.md"
    content = "# Test Policy\n\n## 1. Safety Rules\nAll operators must wear safety gear."
    upload_res = client.post("/api/documents/upload", json={
        "filename": doc_name,
        "content": content
    })
    assert upload_res.status_code == 200
    assert upload_res.json()["chunks_added"] >= 1

    # Fetch detail
    detail_res = client.get(f"/api/documents/{doc_name}")
    assert detail_res.status_code == 200
    assert detail_res.json()["doc_name"] == doc_name

    # Delete document
    del_res = client.delete(f"/api/documents/{doc_name}")
    assert del_res.status_code == 200
    assert "Successfully removed" in del_res.json()["message"]

def test_metrics_endpoint():
    res = client.get("/api/metrics")
    assert res.status_code == 200
    data = res.json()
    assert "total_queries" in data
    assert "avg_latency_ms" in data
