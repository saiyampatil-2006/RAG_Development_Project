import sys
import os
import json

# Add project root to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.engine.rag_pipeline import RAGPipeline
from evals.eval_pipeline import RAGEvaluator, EvaluationSummary

# Quality Gate Thresholds
THRESHOLDS = {
    "min_context_precision": 0.80,
    "min_faithfulness": 0.85,
    "min_citation_precision": 0.80,
    "min_answer_relevance": 0.80,
    "max_p95_latency_ms": 1500.0
}


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    print("=========================================================")
    print("   ENTERPRISE RAG CI EVALUATION GATE RUNNER (ASK MY DOCS) ")
    print("=========================================================\n")

    base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    docs_dir = os.path.join(base_dir, "data", "sample_docs")
    dataset_path = os.path.join(base_dir, "evals", "eval_dataset.json")

    print(f"[*] Loading sample documents from: {docs_dir}")
    pipeline = RAGPipeline(docs_dir=docs_dir)
    print(f"[*] Total indexed chunks: {len(pipeline.chunks)}")

    print(f"[*] Executing evaluation suite on golden dataset: {dataset_path}\n")
    evaluator = RAGEvaluator(pipeline)
    summary: EvaluationSummary = evaluator.run_evaluation(dataset_path)

    print("---------------------------------------------------------")
    print("                    EVALUATION RESULTS                   ")
    print("---------------------------------------------------------")
    print(f"  Total Evaluated Queries : {summary.total_queries}")
    print(f"  Context Precision       : {summary.context_precision:.2%} (Target: >= {THRESHOLDS['min_context_precision']:.0%})")
    print(f"  Faithfulness / Grounded : {summary.faithfulness:.2%} (Target: >= {THRESHOLDS['min_faithfulness']:.0%})")
    print(f"  Citation Precision      : {summary.citation_precision:.2%} (Target: >= {THRESHOLDS['min_citation_precision']:.0%})")
    print(f"  Answer Relevance        : {summary.answer_relevance:.2%} (Target: >= {THRESHOLDS['min_answer_relevance']:.0%})")
    print(f"  Mean Latency            : {summary.mean_latency_ms:.2f} ms")
    print(f"  P95 Latency             : {summary.p95_latency_ms:.2f} ms (Target: <= {THRESHOLDS['max_p95_latency_ms']} ms)")
    print("---------------------------------------------------------\n")

    failures = []
    if summary.context_precision < THRESHOLDS["min_context_precision"]:
        failures.append(f"Context Precision ({summary.context_precision:.2%}) below threshold ({THRESHOLDS['min_context_precision']:.0%})")
    if summary.faithfulness < THRESHOLDS["min_faithfulness"]:
        failures.append(f"Faithfulness ({summary.faithfulness:.2%}) below threshold ({THRESHOLDS['min_faithfulness']:.0%})")
    if summary.citation_precision < THRESHOLDS["min_citation_precision"]:
        failures.append(f"Citation Precision ({summary.citation_precision:.2%}) below threshold ({THRESHOLDS['min_citation_precision']:.0%})")
    if summary.answer_relevance < THRESHOLDS["min_answer_relevance"]:
        failures.append(f"Answer Relevance ({summary.answer_relevance:.2%}) below threshold ({THRESHOLDS['min_answer_relevance']:.0%})")
    if summary.p95_latency_ms > THRESHOLDS["max_p95_latency_ms"]:
        failures.append(f"P95 Latency ({summary.p95_latency_ms} ms) exceeded limit ({THRESHOLDS['max_p95_latency_ms']} ms)")

    if failures:
        print("[FAIL] CI QUALITY GATE FAILED! The following metrics did not meet enterprise requirements:")
        for f in failures:
            print(f"   - {f}")
        sys.exit(1)
    else:
        print("[PASS] SUCCESS! ALL QUALITY GATES PASSED. Ready for Deployment.")
        sys.exit(0)


if __name__ == "__main__":
    main()
