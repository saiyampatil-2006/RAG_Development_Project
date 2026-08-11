import pytest
from src.engine.ingestion import DocumentChunk
from src.engine.citation import CitationGuardrail

def test_citation_extraction_and_grounding():
    guardrail = CitationGuardrail()
    chunks = [
        DocumentChunk(
            chunk_id="c1",
            doc_id="cloud_sec_policy",
            doc_name="cloud_sec_policy.md",
            section_title="Data Encryption Standards",
            content="All sensitive data at rest must be encrypted using AES-256-GCM.",
            start_line=1,
            end_line=5,
            word_count=10
        )
    ]

    answer = (
        "All sensitive data at rest must be encrypted using AES-256-GCM. "
        "[Doc: cloud_sec_policy.md, Sec: Data Encryption Standards]"
    )

    report = guardrail.verify_grounding(answer_text=answer, retrieved_chunks=chunks)
    assert report.citations_found == 1
    assert report.citations_valid == 1
    assert report.faithfulness_score == 1.0
    assert report.is_grounded is True
