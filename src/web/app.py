import os
import sys
from typing import Optional
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

# Add project root to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from src.engine.rag_pipeline import RAGPipeline, RAGPipelineResult
from evals.eval_pipeline import RAGEvaluator

app = FastAPI(
    title="Production RAG - Ask My Docs API",
    description="Domain-Specific Enterprise RAG system with Hybrid Retrieval, Cross-Encoder Reranking, Citation Enforcement, and CI Evaluation.",
    version="1.0.0"
)

# Initialize RAG Pipeline with sample documents
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
DOCS_DIR = os.path.join(BASE_DIR, "data", "sample_docs")
EVAL_DATASET_PATH = os.path.join(BASE_DIR, "evals", "eval_dataset.json")

if not os.path.exists(DOCS_DIR):
    alt_docs = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "data", "sample_docs"))
    if os.path.exists(alt_docs):
        DOCS_DIR = alt_docs

if not os.path.exists(EVAL_DATASET_PATH):
    alt_eval = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "evals", "eval_dataset.json"))
    if os.path.exists(alt_eval):
        EVAL_DATASET_PATH = alt_eval

rag_pipeline = RAGPipeline(docs_dir=DOCS_DIR if os.path.exists(DOCS_DIR) else None)

class QueryRequest(BaseModel):
    query: str
    top_k_hybrid: int = 10
    top_n_rerank: int = 3
    use_gemini: bool = False
    api_key: Optional[str] = None

class DocumentIngestRequest(BaseModel):
    filename: str
    content: str

@app.post("/api/query", response_model=RAGPipelineResult)
def query_rag(req: QueryRequest):
    if not req.query.strip():
        raise HTTPException(status_code=400, detail="Query cannot be empty")

    result = rag_pipeline.query(
        query_str=req.query,
        top_k_hybrid=req.top_k_hybrid,
        top_n_rerank=req.top_n_rerank,
        use_gemini=req.use_gemini,
        api_key=req.api_key
    )
    return result

@app.get("/api/documents")
def get_documents():
    docs_summary = {}
    for c in rag_pipeline.chunks:
        if c.doc_name not in docs_summary:
            docs_summary[c.doc_name] = {"doc_name": c.doc_name, "chunk_count": 0, "sections": set()}
        docs_summary[c.doc_name]["chunk_count"] += 1
        docs_summary[c.doc_name]["sections"].add(c.section_title)

    result = []
    for d in docs_summary.values():
        result.append({
            "doc_name": d["doc_name"],
            "chunk_count": d["chunk_count"],
            "sections": list(d["sections"])
        })
    return {"documents": result, "total_chunks": len(rag_pipeline.chunks)}

@app.get("/api/documents/{doc_name}")
def get_document_detail(doc_name: str):
    doc_chunks = [c.model_dump() for c in rag_pipeline.chunks if c.doc_name.lower() == doc_name.lower()]
    if not doc_chunks:
        raise HTTPException(status_code=404, detail=f"Document '{doc_name}' not found")
    return {
        "doc_name": doc_name,
        "chunk_count": len(doc_chunks),
        "chunks": doc_chunks
    }

@app.post("/api/documents/upload")
def upload_document(req: DocumentIngestRequest):
    if not req.filename or not req.content:
        raise HTTPException(status_code=400, detail="Filename and content required")

    chunks_added = rag_pipeline.add_document(req.filename, req.content)
    return {"message": f"Successfully indexed '{req.filename}'", "chunks_added": chunks_added, "total_chunks": len(rag_pipeline.chunks)}

@app.delete("/api/documents/{doc_name}")
def delete_document(doc_name: str):
    removed = rag_pipeline.remove_document(doc_name)
    if removed == 0:
        raise HTTPException(status_code=404, detail=f"Document '{doc_name}' not found in index")
    return {"message": f"Successfully removed document '{doc_name}' ({removed} chunks deleted)", "total_chunks": len(rag_pipeline.chunks)}

@app.post("/api/documents/clear")
def clear_all_documents():
    rag_pipeline.clear_documents()
    return {"message": "Successfully cleared all documents from RAG index", "total_chunks": 0}

@app.get("/api/health")
def get_health():
    return {
        "status": "healthy",
        "service": "Enterprise RAG AskMyDocs",
        "version": "1.0.0",
        "chunks_indexed": len(rag_pipeline.chunks)
    }

@app.get("/api/metrics")
def get_metrics():
    return rag_pipeline.get_metrics()

@app.get("/api/eval/run")
def run_eval_suite():
    evaluator = RAGEvaluator(rag_pipeline)
    summary = evaluator.run_evaluation(EVAL_DATASET_PATH)
    return summary.model_dump()

# Serve static files
STATIC_DIR = os.path.join(os.path.dirname(__file__), "static")
if not os.path.exists(STATIC_DIR):
    alt_static = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src", "web", "static"))
    if os.path.exists(alt_static):
        STATIC_DIR = alt_static

if os.path.exists(STATIC_DIR):
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

@app.get("/")
def read_root():
    index_path = os.path.join(STATIC_DIR, "index.html") if os.path.exists(STATIC_DIR) else ""
    if index_path and os.path.exists(index_path):
        return FileResponse(index_path)
    return JSONResponse({"status": "healthy", "service": "Enterprise RAG AskMyDocs API", "message": "Visit /docs for OpenAPI documentation"})

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)
