import os
import pytest
from src.engine.rag_pipeline import RAGPipeline

def test_full_rag_pipeline():
    base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    docs_dir = os.path.join(base_dir, "data", "sample_docs")

    pipeline = RAGPipeline(docs_dir=docs_dir)
    assert len(pipeline.chunks) > 0

    res = pipeline.query("What is the session timeout for production consoles?")
    assert res.query == "What is the session timeout for production consoles?"
    assert len(res.retrieved_chunks) > 0
    assert len(res.reranked_chunks) > 0
    assert "citation_report" in res.model_dump()
    assert res.citation_report["faithfulness_score"] >= 0.85
