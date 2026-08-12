/**
 * Enterprise RAG Ask My Docs - 3D Fluid Web Application Logic
 * Integrates FastAPI API Endpoints with Three.js 3D Particle Sphere visuals.
 */

document.addEventListener("DOMContentLoaded", () => {
    // UI Elements
    const tabButtons = document.querySelectorAll(".tab-btn");
    const tabContents = document.querySelectorAll(".tab-content");
    const queryInput = document.getElementById("queryInput");
    const btnSearch = document.getElementById("btnSearch");
    const btnSearchText = document.getElementById("btnSearchText");
    const toggleGemini = document.getElementById("toggleGemini");
    const apiKeyWrapper = document.getElementById("apiKeyWrapper");
    const apiKeyInput = document.getElementById("apiKeyInput");
    const answerBody = document.getElementById("answerBody");
    const modeBadge = document.getElementById("modeBadge");
    const latencyBadge = document.getElementById("latencyBadge");
    const rerankedChunkList = document.getElementById("rerankedChunkList");
    
    // Header Stats
    const navChunks = document.getElementById("navChunks");
    const navLatency = document.getElementById("navLatency");

    // Guardrail Report Elements
    const reportGrounded = document.getElementById("reportGrounded");
    const reportCitationsCount = document.getElementById("reportCitationsCount");
    const reportPenalty = document.getElementById("reportPenalty");
    const guardrailStatus = document.getElementById("guardrailStatus");

    // Documents Tab
    const docsList = document.getElementById("docsList");
    const btnRefreshDocs = document.getElementById("btnRefreshDocs");
    const docFilename = document.getElementById("docFilename");
    const docContent = document.getElementById("docContent");
    const btnUploadDoc = document.getElementById("btnUploadDoc");

    // CI Benchmark Tab
    const btnRunEval = document.getElementById("btnRunEval");

    // Tab Switching Logic
    tabButtons.forEach(btn => {
        btn.addEventListener("click", () => {
            const tabId = btn.getAttribute("data-tab");
            
            tabButtons.forEach(b => b.classList.remove("active"));
            tabContents.forEach(c => c.classList.remove("active"));

            btn.classList.add("active");
            document.getElementById(tabId).classList.add("active");

            // Trigger particle sphere motion on tab change
            if (window.particleEngine) {
                window.particleEngine.triggerPulse();
            }
        });
    });

    // Toggle Gemini API key input
    toggleGemini.addEventListener("change", (e) => {
        apiKeyWrapper.style.display = e.target.checked ? "block" : "none";
    });

    // Preset Sample Query Chips
    document.querySelectorAll(".chip[data-query]").forEach(chip => {
        chip.addEventListener("click", () => {
            const query = chip.getAttribute("data-query");
            queryInput.value = query;
            executeSearch();
        });
    });

    // Execute Search Trigger
    btnSearch.addEventListener("click", executeSearch);
    queryInput.addEventListener("keydown", (e) => {
        if (e.key === "Enter") {
            executeSearch();
        }
    });

    async function executeSearch() {
        const query = queryInput.value.trim();
        if (!query) return;

        // Unhide Results Section Grid with smooth popup animation!
        const resultsGrid = document.getElementById("resultsGrid");
        if (resultsGrid) {
            resultsGrid.classList.remove("hidden-results");
            resultsGrid.classList.add("visible-results");
            resultsGrid.scrollIntoView({ behavior: "smooth", block: "nearest" });
        }

        // Trigger 3D Particle Sphere Dissolve / Explosion animation!
        if (window.particleEngine) {
            window.particleEngine.triggerDissolve();
        }

        // Set Loading UI State
        btnSearch.disabled = true;
        btnSearchText.innerHTML = `<div class="spinner"></div> DISSOLVING...`;
        answerBody.innerHTML = `<span style="color: var(--ghost-white);"><i class="fa-solid fa-earth-americas fa-spin"></i> Retrieving grounded context from Earth docs...</span>`;

        try {
            const payload = {
                query: query,
                top_k_hybrid: 10,
                top_n_rerank: 3,
                use_gemini: toggleGemini.checked,
                api_key: apiKeyInput.value.trim() || null
            };

            const response = await fetch("/api/query", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(payload)
            });

            if (!response.ok) {
                const errData = await response.json();
                throw new Error(errData.detail || "Query failed");
            }

            const data = await response.json();
            renderSearchResults(data);
            fetchMetrics();
        } catch (err) {
            answerBody.innerHTML = `<span style="color: var(--accent-magenta);"><i class="fa-solid fa-triangle-exclamation"></i> Error: ${err.message}</span>`;
        } finally {
            btnSearch.disabled = false;
            btnSearchText.innerHTML = `<i class="fa-solid fa-atom"></i> DISSOLVE & SEARCH`;
        }
    }

    function renderSearchResults(data) {
        try {
            // Render Latency & Mode
            latencyBadge.textContent = `${data.latency_ms} ms`;
            modeBadge.textContent = data.generation_mode;

            // Render Grounded Answer with highlighted Citation Pills
            let answerText = data.answer;
            const citationRegex = /\[Doc:\s*([^,]+),\s*Sec:\s*([^\]]+)\]/g;

            const formattedAnswer = escapeHtml(answerText).replace(/&lbrack;Doc:\s*([^,]+),\s*Sec:\s*(&rsqb;|[^&]+)&rsqb;/g, (match, docName, secTitle) => {
                const cleanDoc = docName.trim();
                const cleanSec = secTitle.replace(/&rsqb;$/, '').trim();
                return `<span class="citation-pill" title="Click to view section source" onclick="highlightChunkSource('${escapeJsString(cleanDoc)}', '${escapeJsString(cleanSec)}')"><i class="fa-solid fa-bookmark"></i> ${cleanDoc} • ${cleanSec}</span>`;
            }).replace(citationRegex, (match, docName, secTitle) => {
                return `<span class="citation-pill" title="Click to view section source" onclick="highlightChunkSource('${escapeJsString(docName.trim())}', '${escapeJsString(secTitle.trim())}')"><i class="fa-solid fa-bookmark"></i> ${docName.trim()} • ${secTitle.trim()}</span>`;
            });

            answerBody.innerHTML = formattedAnswer;

            // Render Guardrail Verification Report
            const report = data.citation_report;
            reportGrounded.textContent = report.is_grounded ? "PASSED (100% Grounded)" : "FAILED (Ungrounded claims)";
            reportGrounded.style.color = report.is_grounded ? "var(--accent-emerald)" : "var(--accent-magenta)";
            reportCitationsCount.textContent = report.citations_found !== undefined ? report.citations_found : 0;
            const hallucinations = report.hallucinations_detected !== undefined ? report.hallucinations_detected : 0;
            const faithfulness = report.faithfulness_score !== undefined ? report.faithfulness_score : 1.0;
            reportPenalty.textContent = `${hallucinations} detected (Faithfulness: ${(faithfulness * 100).toFixed(0)}%)`;
            guardrailStatus.textContent = report.is_grounded ? "PASSED" : "FAILED";
            guardrailStatus.className = report.is_grounded ? "status-passed" : "status-failed";

            // Render Top Reranked Chunks
            rerankedChunkList.innerHTML = "";
            data.reranked_chunks.forEach((c, idx) => {
                const chunkEl = document.createElement("div");
                chunkEl.className = "chunk-item";
                chunkEl.id = `chunk-card-${c.doc_name}-${c.section_title}`.replace(/\s+/g, '-');
                chunkEl.innerHTML = `
                    <div class="chunk-item-header">
                        <span class="chunk-doc-name">#${idx + 1} ${escapeHtml(c.doc_name)}</span>
                        <div class="chunk-scores">
                            <span class="score-badge" style="color: var(--accent-cyan);" title="Cross-Encoder Rerank Score">Score: ${c.cross_encoder_score.toFixed(3)}</span>
                        </div>
                    </div>
                    <div style="font-size: 0.78rem; color: var(--accent-violet); font-weight: 600; margin-bottom: 0.3rem;">${escapeHtml(c.section_title)}</div>
                    <div class="chunk-snippet">${escapeHtml(c.content)}</div>
                `;
                rerankedChunkList.appendChild(chunkEl);
            });

            // Render Hybrid Retrieval Visualizer Tab Meters
            renderVisualizerMeters(data.retrieved_chunks);
        } catch (err) {
            console.error("Error rendering search results:", err);
            answerBody.innerHTML += `<div style="color: var(--accent-magenta); margin-top: 0.5rem;"><i class="fa-solid fa-triangle-exclamation"></i> Warning: Render error - ${escapeHtml(err.message)}</div>`;
        }
    }

    function renderVisualizerMeters(chunks) {
        const bm25Meters = document.getElementById("bm25Meters");
        const denseMeters = document.getElementById("denseMeters");
        const rrfMeters = document.getElementById("rrfMeters");

        bm25Meters.innerHTML = "";
        denseMeters.innerHTML = "";
        rrfMeters.innerHTML = "";

        if (!chunks || chunks.length === 0) return;

        const maxBM25 = Math.max(...chunks.map(c => c.sparse_score), 0.0001);
        const maxDense = Math.max(...chunks.map(c => c.dense_score), 0.0001);
        const maxRRF = Math.max(...chunks.map(c => c.rrf_score), 0.0001);

        chunks.slice(0, 5).forEach(c => {
            // BM25 Meter
            const bmPct = Math.min(100, Math.max(5, Math.round((c.sparse_score / maxBM25) * 100)));
            bm25Meters.innerHTML += `
                <div class="vis-meter-item">
                    <div class="vis-meter-label">
                        <span>${escapeHtml(c.doc_name)} (${escapeHtml(c.section_title)})</span>
                        <span style="color: var(--ghost-white); font-family: var(--font-mono);">${c.sparse_score.toFixed(2)}</span>
                    </div>
                    <div class="vis-meter-bar-bg">
                        <div class="vis-meter-bar-fill fill-ghost" style="width: ${bmPct}%;"></div>
                    </div>
                </div>
            `;

            // Dense Meter
            const densePct = Math.min(100, Math.max(5, Math.round((c.dense_score / maxDense) * 100)));
            denseMeters.innerHTML += `
                <div class="vis-meter-item">
                    <div class="vis-meter-label">
                        <span>${escapeHtml(c.doc_name)} (${escapeHtml(c.section_title)})</span>
                        <span style="color: var(--ghost-white); font-family: var(--font-mono);">${c.dense_score.toFixed(3)}</span>
                    </div>
                    <div class="vis-meter-bar-bg">
                        <div class="vis-meter-bar-fill fill-ghost" style="width: ${densePct}%;"></div>
                    </div>
                </div>
            `;

            // RRF Meter
            const rrfPct = Math.min(100, Math.max(5, Math.round((c.rrf_score / maxRRF) * 100)));
            rrfMeters.innerHTML += `
                <div class="vis-meter-item">
                    <div class="vis-meter-label">
                        <span>${escapeHtml(c.doc_name)} (${escapeHtml(c.section_title)})</span>
                        <span style="color: var(--ghost-white); font-family: var(--font-mono);">${c.rrf_score.toFixed(4)}</span>
                    </div>
                    <div class="vis-meter-bar-bg">
                        <div class="vis-meter-bar-fill fill-ghost" style="width: ${rrfPct}%;"></div>
                    </div>
                </div>
            `;
        });
    }

    function escapeJsString(str) {
        return str.replace(/\\/g, '\\\\').replace(/'/g, "\\'").replace(/"/g, '\\"');
    }

    // Highlight source chunk on citation click
    window.highlightChunkSource = (docName, secTitle) => {
        const cardId = `chunk-card-${docName}-${secTitle}`.replace(/\s+/g, '-');
        const el = document.getElementById(cardId);
        if (el) {
            el.scrollIntoView({ behavior: 'smooth', block: 'center' });
            el.style.borderColor = 'var(--accent-cyan)';
            el.style.boxShadow = '0 0 20px var(--accent-cyan)';
            setTimeout(() => {
                el.style.borderColor = 'var(--border-glass)';
                el.style.boxShadow = 'none';
            }, 2000);
        }
    };

    // Document Ingestion & Corpus Explorer
    btnRefreshDocs.addEventListener("click", fetchDocuments);

    async function fetchDocuments() {
        try {
            const res = await fetch("/api/documents");
            const data = await res.json();
            
            navChunks.textContent = data.total_chunks;
            
            docsList.innerHTML = "";
            if (data.documents.length === 0) {
                docsList.innerHTML = `<p style="font-size: 0.88rem; color: var(--text-muted);">No documents indexed yet. Upload a document using the form on the right.</p>`;
                return;
            }
            data.documents.forEach(doc => {
                const docCard = document.createElement("div");
                docCard.className = "chunk-item";
                docCard.innerHTML = `
                    <div class="chunk-item-header">
                        <span class="chunk-doc-name" style="font-size: 0.95rem;"><i class="fa-solid fa-file-lines"></i> ${escapeHtml(doc.doc_name)}</span>
                        <div style="display: flex; gap: 0.5rem; align-items: center;">
                            <span class="score-badge" style="color: var(--accent-cyan);">${doc.chunk_count} Chunks</span>
                            <button class="btn-delete-doc" onclick="deleteDocumentByName('${escapeJsString(doc.doc_name)}')" title="Delete document" style="background: rgba(255, 75, 75, 0.15); border: 1px solid rgba(255,75,75,0.4); color: #ff6b6b; padding: 0.2rem 0.5rem; border-radius: 4px; cursor: pointer; font-size: 0.75rem;"><i class="fa-solid fa-trash"></i></button>
                        </div>
                    </div>
                    <div style="font-size: 0.8rem; color: var(--text-secondary); margin-top: 0.4rem;">
                        <strong>Sections:</strong> ${doc.sections.map(s => escapeHtml(s)).join(" • ")}
                    </div>
                `;
                docsList.appendChild(docCard);
            });
        } catch (err) {
            docsList.innerHTML = `<p style="color: var(--accent-magenta);">Error loading documents.</p>`;
        }
    }

    window.deleteDocumentByName = async (docName) => {
        if (!confirm(`Are you sure you want to delete '${docName}' from the index?`)) return;
        try {
            const res = await fetch(`/api/documents/${encodeURIComponent(docName)}`, { method: "DELETE" });
            const data = await res.json();
            if (!res.ok) throw new Error(data.detail || "Delete failed");
            if (window.particleEngine) window.particleEngine.triggerPulse();
            fetchDocuments();
            fetchMetrics();
        } catch (err) {
            alert("Error deleting document: " + err.message);
        }
    };

    // Upload New Document
    btnUploadDoc.addEventListener("click", async () => {
        const filename = docFilename.value.trim();
        const content = docContent.value.trim();

        if (!filename || !content) {
            alert("Please provide both a filename and document content.");
            return;
        }

        btnUploadDoc.disabled = true;
        btnUploadDoc.innerHTML = `<div class="spinner"></div> INDEXING...`;

        try {
            const res = await fetch("/api/documents/upload", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ filename, content })
            });

            if (!res.ok) throw new Error("Upload failed");

            const data = await res.json();

            // Trigger particle pulse
            if (window.particleEngine) {
                window.particleEngine.triggerPulse();
            }

            alert(data.message);
            docFilename.value = "";
            docContent.value = "";
            fetchDocuments();
            fetchMetrics();
        } catch (err) {
            alert(`Error: ${err.message}`);
        } finally {
            btnUploadDoc.disabled = false;
            btnUploadDoc.innerHTML = `<i class="fa-solid fa-cloud-arrow-up"></i> INDEX DOCUMENT`;
        }
    });

    // CI Benchmark Suite Execution
    btnRunEval.addEventListener("click", async () => {
        btnRunEval.disabled = true;
        btnRunEval.innerHTML = `<div class="spinner"></div> RUNNING CI EVALUATION...`;

        try {
            const res = await fetch("/api/eval/run");
            const data = await res.json();

            document.getElementById("scoreContextPrec").textContent = `${(data.context_precision * 100).toFixed(1)}%`;
            document.getElementById("scoreFaithfulness").textContent = `${(data.faithfulness * 100).toFixed(1)}%`;
            document.getElementById("scoreCitation").textContent = `${(data.citation_precision * 100).toFixed(1)}%`;
            document.getElementById("scoreRelevance").textContent = `${(data.answer_relevance * 100).toFixed(1)}%`;
            document.getElementById("scoreLatency").textContent = `${data.p95_latency_ms.toFixed(2)} ms`;

            if (window.particleEngine) {
                window.particleEngine.triggerPulse();
            }
        } catch (err) {
            alert("Error running evaluation suite: " + err.message);
        } finally {
            btnRunEval.disabled = false;
            btnRunEval.innerHTML = `<i class="fa-solid fa-play"></i> RUN EVALUATION SUITE`;
        }
    });

    // Fetch System Metrics
    async function fetchMetrics() {
        try {
            const res = await fetch("/api/metrics");
            const data = await res.json();
            navLatency.textContent = `${data.avg_latency_ms} ms`;
        } catch (e) {}
    }

    // Helper: Escape HTML
    function escapeHtml(str) {
        return str
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;")
            .replace(/'/g, "&#039;");
    }

    // Initial Load
    fetchDocuments();
    fetchMetrics();
});
