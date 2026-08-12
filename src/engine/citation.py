import re
from typing import List, Dict, Any, Tuple
from pydantic import BaseModel
from src.engine.ingestion import DocumentChunk

class CitationVerificationReport(BaseModel):
    citations_found: int
    citations_valid: int
    hallucinations_detected: int
    citation_precision: float
    citation_recall: float
    faithfulness_score: float
    verified_claims: List[Dict[str, Any]]
    is_grounded: bool

class CitationGuardrail:
    """
    Enforces strict citation grounding and hallucination verification post-processing.
    Checks that every statement in the generated answer backed by a citation actually exists in the retrieved context.
    """
    def __init__(self, fuzzy_threshold: float = 0.5):
        self.fuzzy_threshold = fuzzy_threshold

    def extract_citations(self, text: str) -> List[Tuple[str, str, str]]:
        """
        Parses text for inline citation tags like:
        [Doc: cloud_sec_policy.md, Sec: Data Encryption Standards]
        """
        pattern = re.compile(r"\[Doc:\s*([^,\]]+)(?:,\s*Sec:\s*([^\]]+))?\]")
        matches = pattern.findall(text)
        return [(m[0].strip(), m[1].strip() if m[1] else "", f"[Doc: {m[0].strip()}{', Sec: ' + m[1].strip() if m[1] else ''}]") for m in matches]

    def verify_grounding(self, answer_text: str, retrieved_chunks: List[DocumentChunk]) -> CitationVerificationReport:
        citations = self.extract_citations(answer_text)
        valid_citations_count = 0
        hallucinations_count = 0
        verified_claims = []

        chunk_by_doc_and_sec: Dict[Tuple[str, str], str] = {}
        chunk_by_doc: Dict[str, List[str]] = {}

        for chunk in retrieved_chunks:
            key = (chunk.doc_name.lower(), chunk.section_title.lower())
            chunk_by_doc_and_sec[key] = chunk.content
            doc_key = chunk.doc_name.lower()
            if doc_key not in chunk_by_doc:
                chunk_by_doc[doc_key] = []
            chunk_by_doc[doc_key].append(chunk.content)

        # Split into claim lines (preserving citation tags attached to sentences)
        sentences = [line.strip() for line in answer_text.splitlines() if line.strip()]

        for sent in sentences:
            sent_citations = self.extract_citations(sent)
            if not sent_citations:
                continue

            # Strip citation tag from sentence to isolate claim
            claim_text = re.sub(r"\[Doc:[^\]]+\]", "", sent).strip()
            if not claim_text:
                continue

            for doc_name, sec_name, raw_tag in sent_citations:
                target_context = ""
                key = (doc_name.lower(), sec_name.lower())

                if key in chunk_by_doc_and_sec:
                    target_context = chunk_by_doc_and_sec[key]
                elif doc_name.lower() in chunk_by_doc:
                    target_context = " ".join(chunk_by_doc[doc_name.lower()])

                if not target_context:
                    hallucinations_count += 1
                    verified_claims.append({
                        "claim": claim_text,
                        "citation": raw_tag,
                        "status": "INVALID_DOC_NOT_RETRIEVED",
                        "match_score": 0.0
                    })
                    continue

                # Check stemmed word overlap between claim and context snippet
                stopwords = {"the", "a", "an", "is", "are", "and", "or", "to", "in", "for", "with", "of", "must", "by", "based", "on", "regarding"}
                claim_words = set([w.lower()[:5] for w in re.findall(r"\w+", claim_text.lower()) if w.lower() not in stopwords])
                context_words = set([w.lower()[:5] for w in re.findall(r"\w+", target_context.lower())])

                if not claim_words:
                    overlap_ratio = 1.0
                else:
                    overlap_ratio = len(claim_words.intersection(context_words)) / len(claim_words)


                if overlap_ratio >= self.fuzzy_threshold:
                    valid_citations_count += 1
                    verified_claims.append({
                        "claim": claim_text,
                        "citation": raw_tag,
                        "status": "VERIFIED_GROUNDED",
                        "match_score": round(overlap_ratio, 2)
                    })
                else:
                    hallucinations_count += 1
                    verified_claims.append({
                        "claim": claim_text,
                        "citation": raw_tag,
                        "status": "UNGROUNDED_CLAIM",
                        "match_score": round(overlap_ratio, 2)
                    })

        total_citations = len(citations)
        precision = (valid_citations_count / total_citations) if total_citations > 0 else 1.0
        hallucination_rate = (hallucinations_count / total_citations) if total_citations > 0 else 0.0
        faithfulness = max(0.0, 1.0 - hallucination_rate)

        # Recall measure against available chunks
        retrieved_docs = {c.doc_name for c in retrieved_chunks}
        cited_docs = {doc for doc, _, _ in citations}
        recall = (len(cited_docs.intersection(retrieved_docs)) / len(retrieved_docs)) if retrieved_docs else 1.0

        is_grounded = faithfulness >= 0.85 and precision >= 0.80

        return CitationVerificationReport(
            citations_found=total_citations,
            citations_valid=valid_citations_count,
            hallucinations_detected=hallucinations_count,
            citation_precision=round(precision, 2),
            citation_recall=round(recall, 2),
            faithfulness_score=round(faithfulness, 2),
            verified_claims=verified_claims,
            is_grounded=is_grounded
        )
