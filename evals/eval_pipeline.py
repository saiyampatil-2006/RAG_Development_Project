import os
import json
import re
import time
from typing import List, Dict, Any
from pydantic import BaseModel
from src.engine.rag_pipeline import RAGPipeline, RAGPipelineResult

class EvaluationSummary(BaseModel):
    total_queries: int
    context_precision: float
    faithfulness: float
    citation_precision: float
    citation_recall: float
    answer_relevance: float
    mean_latency_ms: float
    p95_latency_ms: float
    detailed_results: List[Dict[str, Any]]

class RAGEvaluator:
    """
    RAG Triad & Citation Evaluation Suite.
    Calculates context precision, groundedness, answer relevance, citation accuracy, and response latency.
    """
    def __init__(self, pipeline: RAGPipeline):
        self.pipeline = pipeline

    def run_evaluation(self, eval_dataset_path: str) -> EvaluationSummary:
        if not os.path.exists(eval_dataset_path):
            raise FileNotFoundError(f"Eval dataset file not found at: {eval_dataset_path}")

        with open(eval_dataset_path, "r", encoding="utf-8") as f:
            test_cases = json.load(f)

        context_precision_scores = []
        faithfulness_scores = []
        citation_precision_scores = []
        citation_recall_scores = []
        answer_relevance_scores = []
        latencies = []
        detailed_results = []

        for case in test_cases:
            qid = case["id"]
            query = case["query"]
            target_doc = case["target_doc"].lower()
            target_sec = case.get("target_section", "").lower()
            expected_keywords = case.get("expected_keywords", [])

            res: RAGPipelineResult = self.pipeline.query(query)
            latencies.append(res.latency_ms)

            # 1. Context Precision (Are target docs present in top reranked chunks?)
            reranked_docs = [c["doc_name"].lower() for c in res.reranked_chunks]
            top_doc_match = (target_doc in reranked_docs[:2])
            c_prec = 1.0 if top_doc_match else (0.5 if target_doc in reranked_docs else 0.0)
            context_precision_scores.append(c_prec)

            # 2. Faithfulness & Citation Precision
            c_report = res.citation_report
            faithfulness = c_report["faithfulness_score"]
            cit_prec = c_report["citation_precision"]
            cit_rec = c_report["citation_recall"]

            faithfulness_scores.append(faithfulness)
            citation_precision_scores.append(cit_prec)
            citation_recall_scores.append(cit_rec)

            # 3. Answer Relevance (Keyword coverage)
            ans_lower = res.answer.lower()
            if expected_keywords:
                matched_kw = [kw for kw in expected_keywords if kw.lower() in ans_lower]
                ans_rel = len(matched_kw) / len(expected_keywords)
            else:
                ans_rel = 1.0
            answer_relevance_scores.append(ans_rel)



            detailed_results.append({
                "id": qid,
                "query": query,
                "target_doc": case["target_doc"],
                "generation_mode": res.generation_mode,
                "context_precision": round(c_prec, 2),
                "faithfulness": round(faithfulness, 2),
                "citation_precision": round(cit_prec, 2),
                "answer_relevance": round(ans_rel, 2),
                "latency_ms": res.latency_ms,
                "answer_preview": res.answer[:150] + "..." if len(res.answer) > 150 else res.answer
            })

        mean_lat = sum(latencies) / len(latencies) if latencies else 0.0
        sorted_lat = sorted(latencies)
        p95_idx = int(0.95 * len(sorted_lat))
        p95_lat = sorted_lat[min(p95_idx, len(sorted_lat) - 1)] if sorted_lat else 0.0

        return EvaluationSummary(
            total_queries=len(test_cases),
            context_precision=round(sum(context_precision_scores) / len(context_precision_scores), 3),
            faithfulness=round(sum(faithfulness_scores) / len(faithfulness_scores), 3),
            citation_precision=round(sum(citation_precision_scores) / len(citation_precision_scores), 3),
            citation_recall=round(sum(citation_recall_scores) / len(citation_recall_scores), 3),
            answer_relevance=round(sum(answer_relevance_scores) / len(answer_relevance_scores), 3),
            mean_latency_ms=round(mean_lat, 2),
            p95_latency_ms=round(p95_lat, 2),
            detailed_results=detailed_results
        )
