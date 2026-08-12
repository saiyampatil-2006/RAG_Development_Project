import math
import re
from functools import lru_cache
from typing import List, Dict, Tuple, Any
from rank_bm25 import BM25Okapi
import numpy as np
from src.engine.ingestion import DocumentChunk

@lru_cache(maxsize=4096)
def stem_word(w: str) -> str:
    w = w.lower()
    if len(w) > 4:
        if w.endswith("ing"): return w[:-3]
        if w.endswith("ed"): return w[:-2]
        if w.endswith("ion"): return w[:-3]
        if w.endswith("es"): return w[:-2]
        if w.endswith("s") and not w.endswith("ss"): return w[:-1]
    return w


def tokenize(text: str) -> List[str]:
    """Tokenize and stem text into normalized alphanumeric words."""
    words = re.findall(r"\w+", text.lower())
    return [stem_word(w) for w in words]


def tokenize_chunk(chunk: DocumentChunk) -> List[str]:
    """Tokenize chunk content with section title weighting for structural relevance."""
    body_tokens = tokenize(chunk.content)
    # Give 2x weight boost to section title words
    sec_tokens = tokenize(chunk.section_title) * 2
    return body_tokens + sec_tokens


class DenseVectorStore:
    """
    In-memory vector store supporting cosine similarity retrieval over document chunks.
    Uses sublinear TF-IDF + section header weighting for fast, reproducible retrieval.
    """
    def __init__(self):
        self.chunks: List[DocumentChunk] = []
        self.vocab: Dict[str, int] = {}
        self.idf: np.ndarray = np.array([])
        self.chunk_vectors: np.ndarray = np.array([])

    def index(self, chunks: List[DocumentChunk]):
        self.chunks = chunks
        if not chunks:
            self.vocab = {}
            self.idf = np.array([])
            self.chunk_vectors = np.array([])
            return

        # Build vocabulary
        word_doc_freq: Dict[str, int] = {}
        corpus_tokens = [tokenize_chunk(c) for c in chunks]

        for tokens in corpus_tokens:
            unique_words = set(tokens)
            for w in unique_words:
                word_doc_freq[w] = word_doc_freq.get(w, 0) + 1

        self.vocab = {w: idx for idx, w in enumerate(sorted(word_doc_freq.keys()))}
        num_docs = len(chunks)
        vocab_size = len(self.vocab)

        # IDF calculation with smoothing
        idf_vals = np.zeros(vocab_size, dtype=np.float32)
        for w, idx in self.vocab.items():
            df = word_doc_freq[w]
            idf_vals[idx] = math.log((num_docs + 1.0) / (df + 1.0)) + 1.0
        self.idf = idf_vals

        # Document Vectors using Sublinear TF: (1 + log(tf)) * IDF
        vectors = np.zeros((num_docs, vocab_size), dtype=np.float32)
        for d_idx, tokens in enumerate(corpus_tokens):
            term_counts: Dict[int, int] = {}
            for t in tokens:
                if t in self.vocab:
                    v_idx = self.vocab[t]
                    term_counts[v_idx] = term_counts.get(v_idx, 0) + 1

            for v_idx, count in term_counts.items():
                sublinear_tf = 1.0 + math.log(count)
                vectors[d_idx, v_idx] = sublinear_tf * self.idf[v_idx]

            # L2 Normalize
            norm = np.linalg.norm(vectors[d_idx])
            if norm > 0:
                vectors[d_idx] = vectors[d_idx] / norm

        self.chunk_vectors = vectors

    def search(self, query: str, top_k: int = 10) -> List[Tuple[DocumentChunk, float]]:
        if self.chunk_vectors.size == 0 or not self.vocab:
            return []

        q_tokens = tokenize(query)
        q_counts: Dict[int, int] = {}
        for t in q_tokens:
            if t in self.vocab:
                v_idx = self.vocab[t]
                q_counts[v_idx] = q_counts.get(v_idx, 0) + 1

        if not q_counts:
            # Fallback if no query tokens in vocab: return first top_k chunks with score 0
            return [(self.chunks[i], 0.0) for i in range(min(top_k, len(self.chunks)))]

        q_vec = np.zeros(len(self.vocab), dtype=np.float32)
        for v_idx, count in q_counts.items():
            q_vec[v_idx] = (1.0 + math.log(count)) * self.idf[v_idx]

        q_norm = np.linalg.norm(q_vec)
        if q_norm > 0:
            q_vec = q_vec / q_norm

        scores = np.dot(self.chunk_vectors, q_vec)
        top_indices = np.argsort(scores)[::-1][:top_k]

        return [(self.chunks[idx], float(scores[idx])) for idx in top_indices]


class HybridRetriever:
    """
    Hybrid Retriever integrating BM25 Sparse Search + Dense Vector Search via RRF (Reciprocal Rank Fusion).
    """
    def __init__(self, rrf_k: int = 60):
        self.rrf_k = rrf_k
        self.chunks: List[DocumentChunk] = []
        self.bm25: BM25Okapi = None
        self.vector_store: DenseVectorStore = DenseVectorStore()

    def index(self, chunks: List[DocumentChunk]):
        self.chunks = chunks
        if not chunks:
            self.bm25 = None
            self.vector_store.index([])
            return

        tokenized_corpus = [tokenize_chunk(c) for c in chunks]
        self.bm25 = BM25Okapi(tokenized_corpus)
        self.vector_store.index(chunks)

    def search_sparse(self, query: str, top_k: int = 10) -> List[Tuple[DocumentChunk, float]]:
        if not self.bm25 or not self.chunks:
            return []
        q_tokens = tokenize(query)
        scores = self.bm25.get_scores(q_tokens)
        top_indices = np.argsort(scores)[::-1][:top_k]
        return [(self.chunks[idx], float(scores[idx])) for idx in top_indices]

    def search_dense(self, query: str, top_k: int = 10) -> List[Tuple[DocumentChunk, float]]:
        return self.vector_store.search(query, top_k=top_k)

    def search_hybrid(
        self,
        query: str,
        top_k: int = 5,
        candidate_k: int = 15,
        alpha: float = 0.5
    ) -> List[Dict[str, Any]]:
        """
        Executes BM25 & Dense retrieval, combines candidate ranks using RRF.
        Returns detailed scoring metadata for transparent debugging & UI visualizer.
        """
        sparse_results = self.search_sparse(query, top_k=candidate_k)
        dense_results = self.search_dense(query, top_k=candidate_k)

        sparse_ranks: Dict[str, int] = {}
        sparse_scores: Dict[str, float] = {}
        for rank, (chunk, score) in enumerate(sparse_results, start=1):
            if score > 0:
                sparse_ranks[chunk.chunk_id] = rank
                sparse_scores[chunk.chunk_id] = score

        dense_ranks: Dict[str, int] = {}
        dense_scores: Dict[str, float] = {}
        for rank, (chunk, score) in enumerate(dense_results, start=1):
            if score > 0:
                dense_ranks[chunk.chunk_id] = rank
                dense_scores[chunk.chunk_id] = score

        # Map all candidate chunks
        all_chunk_ids = set(sparse_ranks.keys()).union(set(dense_ranks.keys()))
        if not all_chunk_ids and self.chunks:
            # Fallback if no matching terms: use first candidate_k chunks
            all_chunk_ids = {c.chunk_id for c in self.chunks[:candidate_k]}

        chunk_map = {c.chunk_id: c for c in self.chunks}

        fused_results = []
        for cid in all_chunk_ids:
            if cid not in chunk_map:
                continue
            chunk = chunk_map[cid]
            s_rank = sparse_ranks.get(cid, 999)
            d_rank = dense_ranks.get(cid, 999)

            # RRF Formula
            rrf_score = (1.0 / (self.rrf_k + s_rank)) + (1.0 / (self.rrf_k + d_rank))

            fused_results.append({
                "chunk": chunk,
                "rrf_score": rrf_score,
                "sparse_rank": s_rank if s_rank != 999 else None,
                "dense_rank": d_rank if d_rank != 999 else None,
                "sparse_score": sparse_scores.get(cid, 0.0),
                "dense_score": dense_scores.get(cid, 0.0),
            })

        # Sort by highest RRF score
        fused_results.sort(key=lambda x: x["rrf_score"], reverse=True)
        return fused_results[:top_k]

