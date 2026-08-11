import pytest
from src.engine.ingestion import DocumentChunk
from src.engine.retrieval import HybridRetriever

def test_hybrid_retrieval():
    chunks = [
        DocumentChunk(
            chunk_id="c1",
            doc_id="doc1",
            doc_name="cloud_sec_policy.md",
            section_title="Data Encryption Standards",
            content="All data at rest must be encrypted using AES-256-GCM standard.",
            start_line=1,
            end_line=5,
            word_count=10
        ),
        DocumentChunk(
            chunk_id="c2",
            doc_id="doc2",
            doc_name="fintech_api_spec.md",
            section_title="Rate Limiting",
            content="Enterprise Merchant Tier permits 5000 requests per minute.",
            start_line=1,
            end_line=5,
            word_count=8
        )
    ]

    retriever = HybridRetriever(rrf_k=60)
    retriever.index(chunks)

    # Hybrid Search Query
    results = retriever.search_hybrid("AES-256-GCM encryption", top_k=2)
    assert len(results) > 0
    top_chunk = results[0]["chunk"]
    assert top_chunk.chunk_id == "c1"
    assert "sparse_rank" in results[0]
    assert "dense_rank" in results[0]
