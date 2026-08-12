import os
import time
import re
from typing import List, Dict, Any, Optional
from pydantic import BaseModel
from src.engine.ingestion import DocumentIngestor, DocumentChunk
from src.engine.retrieval import HybridRetriever
from src.engine.reranker import CrossEncoderReranker
from src.engine.citation import CitationGuardrail, CitationVerificationReport

class RAGPipelineResult(BaseModel):
    query: str
    answer: str
    retrieved_chunks: List[Dict[str, Any]]
    reranked_chunks: List[Dict[str, Any]]
    citation_report: Dict[str, Any]
    latency_ms: float
    generation_mode: str

class RAGPipeline:
    """
    Enterprise Production RAG Pipeline.
    Orchestrates Ingestion -> Hybrid Search (BM25 + Vector + RRF) -> Cross-Encoder Rerank -> Citation-Grounded LLM Generation -> Guardrail Verification.
    """
    def __init__(self, docs_dir: Optional[str] = None):
        self.ingestor = DocumentIngestor()
        self.retriever = HybridRetriever(rrf_k=60)
        self.reranker = CrossEncoderReranker()
        self.citation_guardrail = CitationGuardrail()
        self.chunks: List[DocumentChunk] = []
        self._cache: Dict[str, RAGPipelineResult] = {}
        self.metrics = {
            "total_queries": 0,
            "cache_hits": 0,
            "total_latency_ms": 0.0,
            "documents_indexed": 0
        }

        if docs_dir and os.path.exists(docs_dir):
            self.load_directory(docs_dir)

    def load_directory(self, docs_dir: str):
        all_chunks = []
        for root, _, files in os.walk(docs_dir):
            for file in files:
                if file.endswith(".md") or file.endswith(".txt"):
                    filepath = os.path.join(root, file)
                    chunks = self.ingestor.chunk_file(filepath)
                    all_chunks.extend(chunks)
        self.chunks = all_chunks
        self.retriever.index(self.chunks)
        self._cache.clear()
        self.metrics["documents_indexed"] = len(set(c.doc_name for c in self.chunks))

    def add_document(self, filename: str, content: str):
        lines = content.splitlines(keepends=True)
        doc_id = os.path.splitext(filename)[0]
        new_chunks = self.ingestor.chunk_lines(lines, doc_id=doc_id, doc_name=filename)
        self.chunks.extend(new_chunks)
        self.retriever.index(self.chunks)
        self._cache.clear()
        self.metrics["documents_indexed"] = len(set(c.doc_name for c in self.chunks))
        return len(new_chunks)

    def remove_document(self, doc_name: str) -> int:
        initial_len = len(self.chunks)
        self.chunks = [c for c in self.chunks if c.doc_name.lower() != doc_name.lower()]
        removed_count = initial_len - len(self.chunks)
        self.retriever.index(self.chunks)
        self._cache.clear()
        self.metrics["documents_indexed"] = len(set(c.doc_name for c in self.chunks))
        return removed_count

    def clear_documents(self):
        self.chunks.clear()
        self.retriever.index([])
        self._cache.clear()
        self.metrics["documents_indexed"] = 0

    def generate_grounded_answer_local(self, query: str, context_chunks: List[DocumentChunk]) -> str:
        """
        Deterministic, local context-grounded generator for CI evaluation & offline execution.
        Appends mandatory inline citations `[Doc: <doc_name>, Sec: <section_title>]`.
        """
        if not context_chunks:
            return "I cannot answer this request because no relevant context was found in the indexed documentation."

        stopwords = {"what", "is", "the", "for", "in", "to", "how", "does", "on", "a", "an", "of", "and", "are", "be", "with"}
        q_words = set([w.lower()[:5] for w in re.findall(r"\w+", query) if w.lower() not in stopwords])
        key_facts = []

        for chunk in context_chunks:
            # Clean text by removing section header titles
            raw_text = re.sub(r"^[#\s\d.]+", "", chunk.content).strip()
            raw_lines = [l.strip() for l in raw_text.splitlines() if l.strip() and not l.strip().startswith("#")]
            clean_content = " ".join(raw_lines)

            sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", clean_content) if s.strip()]
            best_sentences = []

            for s in sentences:
                s_words = set([w.lower()[:5] for w in re.findall(r"\w+", s)])
                overlap = len(q_words.intersection(s_words))
                best_sentences.append((s, overlap))

            best_sentences.sort(key=lambda x: x[1], reverse=True)

            # Take top 1-2 relevant sentences from this chunk
            selected = [b[0] for b in best_sentences[:2] if b[1] > 0] or ([best_sentences[0][0]] if best_sentences else [])

            for selected_text in selected:
                selected_text = " ".join(selected_text.split())
                citation_tag = f"[Doc: {chunk.doc_name}, Sec: {chunk.section_title}]"
                key_facts.append(f"{selected_text} {citation_tag}")

        # Aggregate top distinct key facts across chunks (up to 3)
        seen_texts = set()
        top_facts = []
        for fact in key_facts:
            raw_claim = re.sub(r"\[Doc:[^\]]+\]", "", fact).strip()
            if raw_claim not in seen_texts:
                seen_texts.add(raw_claim)
                top_facts.append(f"- {fact}")
                if len(top_facts) >= 3:
                    break

        if not top_facts and context_chunks:
            c = context_chunks[0]
            raw_lines = [l.strip() for l in c.content.splitlines() if l.strip() and not l.strip().startswith("#")]
            fallback_text = raw_lines[0] if raw_lines else c.content[:150]
            fallback_text = " ".join(fallback_text.split())
            top_facts = [f"- {fallback_text} [Doc: {c.doc_name}, Sec: {c.section_title}]"]

        answer = (
            f"Based on the enterprise specification:\n\n"
            + "\n".join(top_facts)
        )
        return answer




    def query(
        self,
        query_str: str,
        top_k_hybrid: int = 10,
        top_n_rerank: int = 3,
        use_gemini: bool = False,
        api_key: Optional[str] = None
    ) -> RAGPipelineResult:
        cache_key = f"{query_str.strip().lower()}:{top_k_hybrid}:{top_n_rerank}:{use_gemini}"
        self.metrics["total_queries"] += 1

        if cache_key in self._cache and not use_gemini:
            self.metrics["cache_hits"] += 1
            cached_res = self._cache[cache_key]
            return cached_res

        start_time = time.time()

        # Step 1: Hybrid Retrieval (BM25 + Vector + RRF)
        hybrid_candidates = self.retriever.search_hybrid(
            query=query_str,
            top_k=top_k_hybrid,
            candidate_k=15
        )

        # Step 2: Cross-Encoder Reranking
        reranked_candidates = self.reranker.rerank(
            query=query_str,
            candidate_items=hybrid_candidates,
            top_n=top_n_rerank
        )

        selected_chunks = [c["chunk"] for c in reranked_candidates]

        # Step 3: LLM Generation (Gemini API or Local Grounded Engine)
        gen_mode = "Local Grounded Engine"
        answer_text = ""

        gemini_key = api_key or os.environ.get("GEMINI_API_KEY")
        if use_gemini and gemini_key:
            try:
                from google import genai
                client = genai.Client(api_key=gemini_key)

                context_formatted = "\n\n".join([
                    f"--- DOCUMENT: {c.doc_name} | SECTION: {c.section_title} ---\n{c.content}"
                    for c in selected_chunks
                ])

                system_instruction = (
                    "You are an enterprise AI assistant. Answer the user's question using ONLY the provided context.\n"
                    "For EVERY claim or statement you write, you MUST attach an inline citation in the exact format: "
                    "[Doc: <doc_name>, Sec: <section_title>].\n"
                    "Do NOT extrapolate or invent facts not present in the context."
                )

                prompt = f"Context:\n{context_formatted}\n\nUser Question: {query_str}"
                response = client.models.generate_content(
                    model="gemini-2.5-flash",
                    contents=prompt,
                    config={"system_instruction": system_instruction}
                )
                answer_text = response.text
                gen_mode = "Gemini API (gemini-2.5-flash)"
            except Exception as e:
                # Fallback to local engine if API fails
                answer_text = self.generate_grounded_answer_local(query_str, selected_chunks)
                gen_mode = f"Local Fallback ({str(e)})"
        else:
            answer_text = self.generate_grounded_answer_local(query_str, selected_chunks)

        # Step 4: Citation Enforcement & Verification
        citation_report: CitationVerificationReport = self.citation_guardrail.verify_grounding(
            answer_text=answer_text,
            retrieved_chunks=selected_chunks
        )

        latency_ms = round((time.time() - start_time) * 1000, 2)

        # Convert DocumentChunk models to serializable dicts
        retrieved_serialized = []
        for hc in hybrid_candidates:
            c = hc["chunk"]
            retrieved_serialized.append({
                "chunk_id": c.chunk_id,
                "doc_name": c.doc_name,
                "section_title": c.section_title,
                "content": c.content,
                "start_line": c.start_line,
                "end_line": c.end_line,
                "rrf_score": round(hc["rrf_score"], 4),
                "sparse_rank": hc["sparse_rank"],
                "dense_rank": hc["dense_rank"],
                "sparse_score": round(hc["sparse_score"], 4),
                "dense_score": round(hc["dense_score"], 4)
            })

        reranked_serialized = []
        for rc in reranked_candidates:
            c = rc["chunk"]
            reranked_serialized.append({
                "chunk_id": c.chunk_id,
                "doc_name": c.doc_name,
                "section_title": c.section_title,
                "content": c.content,
                "start_line": c.start_line,
                "end_line": c.end_line,
                "cross_encoder_score": rc["cross_encoder_score"],
                "final_score": rc["final_score"]
            })

        result = RAGPipelineResult(
            query=query_str,
            answer=answer_text,
            retrieved_chunks=retrieved_serialized,
            reranked_chunks=reranked_serialized,
            citation_report=citation_report.model_dump(),
            latency_ms=latency_ms,
            generation_mode=gen_mode
        )

        self.metrics["total_latency_ms"] += latency_ms
        if not use_gemini:
            self._cache[cache_key] = result

        return result

    def get_metrics(self) -> Dict[str, Any]:
        total_q = self.metrics["total_queries"]
        avg_lat = round(self.metrics["total_latency_ms"] / total_q, 2) if total_q > 0 else 0.0
        hit_rate = round((self.metrics["cache_hits"] / total_q) * 100, 1) if total_q > 0 else 0.0
        return {
            "total_queries": total_q,
            "cache_hits": self.metrics["cache_hits"],
            "cache_hit_rate_pct": hit_rate,
            "avg_latency_ms": avg_lat,
            "total_chunks_indexed": len(self.chunks),
            "total_documents_indexed": self.metrics["documents_indexed"]
        }
