document.addEventListener('DOMContentLoaded', () => {
  // Initialize Mermaid
  if (window.mermaid) {
    mermaid.initialize({ startOnLoad: true, theme: 'dark' });
  }

  // Navigation Tabs
  const navBtns = document.querySelectorAll('.nav-btn');
  const tabContents = document.querySelectorAll('.tab-content');

  navBtns.forEach(btn => {
    btn.addEventListener('click', () => {
      navBtns.forEach(b => b.classList.remove('active'));
      tabContents.forEach(c => c.classList.remove('active'));

      btn.classList.add('active');
      const tabId = btn.getAttribute('data-tab');
      document.getElementById(tabId).classList.add('active');

      if (tabId === 'tab-kb') {
        loadKnowledgeBase();
      }
    });
  });

  // Sample Query Chips
  const queryInput = document.getElementById('query-input');
  document.querySelectorAll('.chip-query').forEach(chip => {
    chip.addEventListener('click', () => {
      queryInput.value = chip.getAttribute('data-query');
      executeSearch();
    });
  });

  // Toggle Gemini Key Input
  const chkGemini = document.getElementById('chk-use-gemini');
  const geminiKeyWrap = document.getElementById('gemini-key-input-wrap');
  chkGemini.addEventListener('change', () => {
    if (chkGemini.checked) {
      geminiKeyWrap.classList.remove('hidden');
    } else {
      geminiKeyWrap.classList.add('hidden');
    }
  });

  // Submit Query
  const btnSubmit = document.getElementById('btn-submit-query');
  btnSubmit.addEventListener('click', executeSearch);
  queryInput.addEventListener('keypress', (e) => {
    if (e.key === 'Enter') executeSearch();
  });

  async function executeSearch() {
    const query = queryInput.value.trim();
    if (!query) return;

    const useGemini = chkGemini.checked;
    const apiKey = document.getElementById('gemini-api-key').value.trim();

    const loader = document.getElementById('query-loader');
    const resultsWrapper = document.getElementById('results-wrapper');

    loader.classList.remove('hidden');
    resultsWrapper.classList.add('hidden');

    try {
      const response = await fetch('/api/query', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          query: query,
          use_gemini: useGemini,
          api_key: apiKey || null
        })
      });

      if (!response.ok) {
        throw new Error(`Server returned status ${response.status}`);
      }

      const data = await response.json();
      renderResults(data);
    } catch (err) {
      alert(`Error executing search: ${err.message}`);
    } finally {
      loader.classList.add('hidden');
    }
  }

  function renderResults(data) {
    const resultsWrapper = document.getElementById('results-wrapper');
    resultsWrapper.classList.remove('hidden');

    // Gen Mode Badge
    document.getElementById('badge-gen-mode').innerText = data.generation_mode;

    // Answer Body & Inline Citations
    const answerBody = document.getElementById('answer-body');
    let formattedText = data.answer;
    
    // Replace citation tags with interactive HTML chips
    formattedText = formattedText.replace(/\[Doc:\s*([^,\]]+)(?:,\s*Sec:\s*([^\]]+))?\]/g, (match, doc, sec) => {
      const label = sec ? `${doc} (${sec})` : doc;
      return `<span class="citation-chip" title="${match}">📌 ${label}</span>`;
    });
    answerBody.innerHTML = formattedText;

    // Metrics Report
    const report = data.citation_report;
    document.getElementById('val-faithfulness').innerText = `${Math.round(report.faithfulness_score * 100)}%`;
    document.getElementById('val-cit-precision').innerText = `${Math.round(report.citation_precision * 100)}%`;
    document.getElementById('val-cit-recall').innerText = `${Math.round(report.citation_recall * 100)}%`;
    document.getElementById('val-latency').innerText = `${data.latency_ms} ms`;

    // Verified Claims List
    const claimsContainer = document.getElementById('claims-verification-list');
    claimsContainer.innerHTML = '';
    report.verified_claims.forEach(c => {
      const item = document.createElement('div');
      item.className = 'claim-item';
      item.innerHTML = `
        <span>Claim: "${c.claim.substring(0, 80)}..."</span>
        <span class="claim-status-verified">✓ Grounded (${Math.round(c.match_score * 100)}%)</span>
      `;
      claimsContainer.appendChild(item);
    });

    // Chunks & Score Breakdown List
    const chunksContainer = document.getElementById('chunks-list');
    chunksContainer.innerHTML = '';

    data.reranked_chunks.forEach((chunk, idx) => {
      const card = document.createElement('div');
      card.className = 'chunk-card';

      // Find matching hybrid search item for detailed scores
      const hybridMatch = data.retrieved_chunks.find(r => r.chunk_id === chunk.chunk_id) || {};

      card.innerHTML = `
        <div class="chunk-header">
          <span class="chunk-title">#${idx + 1} ${chunk.doc_name} — ${chunk.section_title}</span>
          <span class="score-tag">Cross-Encoder: ${chunk.cross_encoder_score.toFixed(4)}</span>
        </div>
        <div class="chunk-snippet">${escapeHtml(chunk.content)}</div>
        <div class="rank-details">
          <span>BM25 Rank: ${hybridMatch.sparse_rank || 'N/A'}</span>
          <span>Vector Rank: ${hybridMatch.dense_rank || 'N/A'}</span>
          <span>RRF Score: ${(hybridMatch.rrf_score || 0).toFixed(4)}</span>
        </div>
      `;
      chunksContainer.appendChild(card);
    });
  }

  function escapeHtml(text) {
    return text.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  }

  // Load Knowledge Base
  async function loadKnowledgeBase() {
    try {
      const res = await fetch('/api/documents');
      const data = await res.json();
      const docsGrid = document.getElementById('kb-docs-grid');
      docsGrid.innerHTML = '';

      data.documents.forEach(doc => {
        const card = document.createElement('div');
        card.className = 'doc-card';

        const sectionsHtml = doc.sections.map(s => `<span class="section-tag">${s}</span>`).join('');
        card.innerHTML = `
          <h3>📄 ${doc.doc_name}</h3>
          <p style="color: var(--text-muted); font-size: 13px; margin-bottom: 12px;">Total Chunks: ${doc.chunk_count}</p>
          <div>${sectionsHtml}</div>
        `;
        docsGrid.appendChild(card);
      });
    } catch (err) {
      console.error("Failed to load KB documents", err);
    }
  }

  // Add Document Modal
  const modalUpload = document.getElementById('modal-upload');
  document.getElementById('btn-open-upload').addEventListener('click', () => {
    modalUpload.classList.remove('hidden');
  });
  document.getElementById('btn-close-upload').addEventListener('click', () => {
    modalUpload.classList.add('hidden');
  });

  document.getElementById('btn-submit-upload').addEventListener('click', async () => {
    const filename = document.getElementById('upload-filename').value.trim();
    const content = document.getElementById('upload-content').value.trim();

    if (!filename || !content) {
      alert("Please enter both filename and content.");
      return;
    }

    try {
      const res = await fetch('/api/documents/upload', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ filename, content })
      });
      const data = await res.json();
      alert(data.message);
      modalUpload.classList.add('hidden');
      loadKnowledgeBase();
    } catch (err) {
      alert(`Failed to index document: ${err.message}`);
    }
  });

  // Run Live CI Benchmark
  document.getElementById('btn-run-eval').addEventListener('click', async () => {
    const btn = document.getElementById('btn-run-eval');
    btn.innerText = "⏳ Running CI Evaluation Suite...";
    btn.disabled = true;

    try {
      const res = await fetch('/api/eval/run');
      const data = await res.json();

      document.getElementById('eval-metrics-row').classList.remove('hidden');
      document.getElementById('eval-table-container').classList.remove('hidden');

      document.getElementById('eval-val-cp').innerText = `${Math.round(data.context_precision * 100)}%`;
      document.getElementById('eval-val-faith').innerText = `${Math.round(data.faithfulness * 100)}%`;
      document.getElementById('eval-val-cit').innerText = `${Math.round(data.citation_precision * 100)}%`;
      document.getElementById('eval-val-lat').innerText = `${data.p95_latency_ms} ms`;

      const tbody = document.getElementById('eval-table-body');
      tbody.innerHTML = '';

      data.detailed_results.forEach(row => {
        const tr = document.createElement('tr');
        tr.innerHTML = `
          <td><strong>${row.id}</strong></td>
          <td>${row.query}</td>
          <td><code>${row.target_doc}</code></td>
          <td><span style="color: var(--accent-success); font-weight:600;">${Math.round(row.context_precision * 100)}%</span></td>
          <td><span style="color: var(--accent-success); font-weight:600;">${Math.round(row.faithfulness * 100)}%</span></td>
          <td>${row.latency_ms} ms</td>
        `;
        tbody.appendChild(tr);
      });
    } catch (err) {
      alert(`Evaluation failed: ${err.message}`);
    } finally {
      btn.innerText = "▶ Run Live CI Benchmark";
      btn.disabled = false;
    }
  });
});
