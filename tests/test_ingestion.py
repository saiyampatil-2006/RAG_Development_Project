import pytest
from src.engine.ingestion import DocumentIngestor

def test_document_chunking():
    ingestor = DocumentIngestor(target_chunk_size=100)
    lines = [
        "# Security Policy\n",
        "This is line 2 of security policy.\n",
        "## Encryption Rules\n",
        "AES-256-GCM is required for data at rest.\n"
    ]
    chunks = ingestor.chunk_lines(lines, doc_id="test_sec", doc_name="test_sec.md")
    assert len(chunks) == 2
    assert chunks[0].section_title == "Security Policy"
    assert chunks[1].section_title == "Encryption Rules"
    assert "AES-256-GCM" in chunks[1].content
