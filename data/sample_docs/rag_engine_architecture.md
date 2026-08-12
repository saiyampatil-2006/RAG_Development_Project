# Enterprise RAG Engine Architecture & Specification

## 1. Header-Aware Document Ingestion & Chunking
The ingestion pipeline implements structural markdown chunking. 
It preserves document hierarchy, section headings, and line numbers to maintain strict citation lineage.
- Target chunk size is default 350 words with a 50-word sliding overlap window.
- Every chunk includes metadata containing `doc_name`, `section_title`, `start_line`, and `end_line`.

## 2. Hybrid Retrieval Strategy (BM25 + Dense Vector Store)
Retrieval combines sparse keyword matching with dense vector semantic search using Reciprocal Rank Fusion (RRF).
- Sparse search uses BM25Okapi with normalized token stemming.
- Dense search calculates normalized TF-IDF cosine similarity across document vocabulary vectors.
- Candidate ranks from both search methods are merged using RRF formula: $RRF(d) = \sum \frac{1}{k + r(d)}$ with default $k = 60$.

## 3. Cross-Encoder Reranking
Top candidate chunks retrieved from hybrid search undergo joint cross-attention reranking.
- Cross-encoder evaluates query and candidate chunk content simultaneously.
- Scores incorporate unigram match density, bigram sequence alignment, and section header relevance.
- Returns top-N precise context chunks for answer generation.

## 4. Citation Enforcement & Guardrail Verification
Post-processing guardrails verify that every statement in the generated output is grounded in retrieved documentation.
- Answers attach mandatory inline citation tags `[Doc: <doc_name>, Sec: <section_title>]`.
- Guardrail parser extracts claims and measures stemmed word overlap against the cited section content.
- Claims falling below the 50% grounding threshold are flagged as ungrounded hallucinations.
