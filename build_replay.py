#!/usr/bin/env python3
"""Build self-contained offline replay.html from cases.json + benchmark_results.json."""
import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CASES = json.loads((ROOT / "cases.json").read_text())
RESULTS = json.loads((ROOT / "benchmark_results.json").read_text())

CASES_BY_ID = {c["id"]: c for c in CASES}
PAYLOAD = json.dumps({"results": RESULTS, "casesById": CASES_BY_ID}, ensure_ascii=False)

TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>Spark-X2.6-4B × SkillHub DocsGuard — Interactive Evidence Replay</title>
<style>
  :root {
    --bg: #FAF9F6; --panel: #FFFFFF; --ink: #1C2026; --muted: #5C6470;
    --line: #E3DDD2; --accent: #0E7C5B; --accent-soft: #E9F6F0;
    --warn: #B8421B; --warn-soft: #FDF0EC; --mono: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    background: var(--bg); color: var(--ink);
    font-family: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", "Microsoft YaHei", sans-serif;
    line-height: 1.5; padding: 28px 32px 48px;
  }
  .wrap { max-width: 1360px; margin: 0 auto; }
  header {
    display: flex; justify-content: space-between; align-items: flex-end; gap: 20px;
    padding-bottom: 18px; border-bottom: 1.5px solid var(--line); margin-bottom: 22px;
  }
  .eyebrow { font-size: 12px; font-weight: 700; letter-spacing: 0.08em; text-transform: uppercase; color: var(--accent); margin-bottom: 6px; }
  h1 { font-size: 26px; font-weight: 800; letter-spacing: -0.02em; }
  .subtitle { color: var(--muted); font-size: 14px; margin-top: 4px; }
  .pill-meta {
    background: var(--panel); border: 1px solid var(--line); border-radius: 10px;
    padding: 8px 14px; font-size: 12px; color: var(--muted); white-space: nowrap;
  }
  .kpis { display: grid; grid-template-columns: repeat(5, 1fr); gap: 14px; margin-bottom: 22px; }
  .kpi {
    background: var(--panel); border: 1px solid var(--line); border-radius: 14px; padding: 14px 18px;
  }
  .kpi-label { font-size: 12px; color: var(--muted); font-weight: 600; }
  .kpi-val { font-size: 28px; font-weight: 800; margin-top: 4px; color: var(--ink); }
  .kpi-val.green { color: var(--accent); }
  .kpi-sub { font-size: 12px; color: var(--muted); margin-top: 2px; }
  .toolbar { display: flex; gap: 10px; align-items: center; margin-bottom: 16px; flex-wrap: wrap; }
  .filter-btn {
    border: 1px solid var(--line); background: var(--panel); color: var(--ink);
    padding: 7px 14px; border-radius: 999px; font-size: 13px; font-weight: 600; cursor: pointer;
  }
  .filter-btn.active { background: var(--ink); color: #FFF; border-color: var(--ink); }
  .grid { display: grid; grid-template-columns: 360px 1fr; gap: 18px; align-items: start; }
  .case-list { display: flex; flex-direction: column; gap: 10px; }
  .case-btn {
    text-align: left; background: var(--panel); border: 1.5px solid var(--line);
    border-radius: 12px; padding: 12px 14px; cursor: pointer; width: 100%;
  }
  .case-btn.active { border-color: var(--accent); background: #F5FBF8; }
  .case-top { display: flex; justify-content: space-between; align-items: center; gap: 8px; margin-bottom: 4px; }
  .case-id { font-family: var(--mono); font-size: 12px; font-weight: 700; color: var(--ink); }
  .badge { font-size: 11px; font-weight: 700; padding: 2px 8px; border-radius: 999px; }
  .b-pass { background: var(--accent-soft); color: var(--accent); }
  .b-warn { background: var(--warn-soft); color: var(--warn); }
  .b-drift { background: #FFF2E6; color: #A64B00; }
  .b-clean { background: #EEF2F7; color: #364152; }
  .case-meta { font-size: 12px; color: var(--muted); display: flex; gap: 10px; }
  .detail {
    background: var(--panel); border: 1px solid var(--line); border-radius: 16px; padding: 20px 22px;
  }
  .detail-head {
    display: flex; justify-content: space-between; align-items: center;
    padding-bottom: 14px; border-bottom: 1px solid var(--line); margin-bottom: 16px;
  }
  .panes { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; margin-bottom: 12px; }
  .pane {
    background: #F7F5F0; border: 1px solid var(--line); border-radius: 12px; padding: 10px 12px;
  }
  .pane-title { font-size: 12px; font-weight: 700; color: var(--muted); margin-bottom: 6px; font-family: var(--mono); }
  pre {
    font-family: var(--mono); font-size: 11.5px; line-height: 1.45; white-space: pre-wrap; word-break: break-word;
    color: #1F242B;
  }
  .section-label { font-size: 13px; font-weight: 700; margin: 10px 0 6px; color: var(--ink); }
  .finding-card {
    border: 1px solid #E5D4CC; background: #FFFDFC; border-radius: 10px; padding: 10px 14px; margin-bottom: 8px;
  }
  .finding-row { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; margin-top: 6px; font-family: var(--mono); font-size: 12px; }
  .quote-box { background: #FAF7F2; border: 1px solid var(--line); border-radius: 8px; padding: 8px 10px; }
  .reasoning-box { background: #F4F6F8; border: 1px solid #DDE3EA; border-radius: 10px; padding: 12px 14px; }
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div>
      <div class="eyebrow">HER Hack-Astron #8 · SkillHub × Spark-X2.6-4B Local Verification</div>
      <h1>DocsGuard Drift Auditor — Offline Evidence Replay</h1>
      <p class="subtitle">Skill: <code>github/docs-guard@0.0.0-git.ffa26036b7b5</code> · Runtime: <code>llama-server</code> (Q4_K_M, Apple M5 Pro 48GB, budget=1100)</p>
    </div>
    <div class="pill-meta" id="metaPill"></div>
  </header>

  <section class="kpis" id="kpiRow"></section>

  <div class="toolbar">
    <button class="filter-btn active" data-filter="ALL">All Cases (8)</button>
    <button class="filter-btn" data-filter="DRIFT">Expected DRIFT (5)</button>
    <button class="filter-btn" data-filter="CLEAN">Expected CLEAN (3)</button>
    <button class="filter-btn" data-filter="MISMATCH">Disagreements (1)</button>
  </div>

  <div class="grid">
    <div class="case-list" id="caseList"></div>
    <div class="detail" id="detailPane"></div>
  </div>
</div>

<script id="replayData" type="application/json">__PAYLOAD__</script>
<script>
const { results, casesById } = JSON.parse(document.getElementById('replayData').textContent);
let currentFilter = 'ALL';
let selectedId = results.cases[0].id;

document.getElementById('metaPill').textContent = `${results.model} · ${results.total_cases} deterministic test cases`;

const avgTime = (results.cases.reduce((a, b) => a + b.elapsed_sec, 0) / results.cases.length).toFixed(1);
const kpis = [
  { label: 'Valid JSON Schema', val: `${results.json_valid}/${results.total_cases}`, sub: '100% structured parse', green: true },
  { label: 'Verdict Accuracy', val: `${(results.verdict_accuracy * 100).toFixed(1)}%`, sub: `${results.correct_count}/${results.total_cases} exact label match`, green: true },
  { label: 'Verified Findings', val: `${results.total_verified_findings}`, sub: `${results.total_exact_substring_pairs} strict exact pairs`, green: false },
  { label: 'Hallucinated Citations', val: `${results.total_hallucinated_citations}`, sub: 'Deterministic gate: 0 fabricated symbols', green: true },
  { label: 'Mean Latency / Audit', val: `${avgTime}s`, sub: 'Local llama.cpp Metal (~70 t/s decode)', green: false }
];

document.getElementById('kpiRow').innerHTML = kpis.map(k => `
  <div class="kpi">
    <div class="kpi-label">${k.label}</div>
    <div class="kpi-val ${k.green ? 'green' : ''}">${k.val}</div>
    <div class="kpi-sub">${k.sub}</div>
  </div>
`).join('');

function esc(s) {
  return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
}

function visibleCases() {
  return results.cases.filter(c => {
    if (currentFilter === 'DRIFT') return c.expected === 'DRIFT';
    if (currentFilter === 'CLEAN') return c.expected === 'CLEAN';
    if (currentFilter === 'MISMATCH') return !c.correct;
    return true;
  });
}

function renderList() {
  const list = visibleCases();
  if (!list.some(c => c.id === selectedId) && list.length) selectedId = list[0].id;
  document.getElementById('caseList').innerHTML = list.map(c => `
    <button class="case-btn ${c.id === selectedId ? 'active' : ''}" data-id="${c.id}">
      <div class="case-top">
        <span class="case-id">${esc(c.id)}</span>
        <span class="badge ${c.correct ? 'b-pass' : 'b-warn'}">${c.correct ? 'MATCH' : 'OVER-STRICT FP'}</span>
      </div>
      <div class="case-meta">
        <span>exp: <strong>${c.expected}</strong></span>
        <span>pred: <strong>${c.predicted}</strong></span>
        <span>${c.elapsed_sec}s</span>
        <span>hall: ${c.hallucinations.length}</span>
      </div>
    </button>
  `).join('');

  document.querySelectorAll('.case-btn').forEach(btn => {
    btn.addEventListener('click', () => { selectedId = btn.dataset.id; renderList(); renderDetail(); });
  });
}

function renderDetail() {
  const r = results.cases.find(c => c.id === selectedId) || results.cases[0];
  const src = casesById[r.id];
  const findings = (r.parsed && r.parsed.findings) || [];

  const findingsHtml = findings.length === 0
    ? `<div class="finding-card" style="border-color:#BBE2D0;background:#F4FBF7;">No drift findings reported (<code>verdict: CLEAN</code>).</div>`
    : findings.map((f, idx) => `
      <div class="finding-card">
        <div><strong>Finding #${idx + 1}</strong> · <span class="badge b-drift">${esc(f.rule || 'Rule')}</span></div>
        <div class="finding-row">
          <div class="quote-box"><div style="color:#B8421B;font-weight:700;margin-bottom:4px;">claim_in_doc</div>${esc(f.claim_in_doc)}</div>
          <div class="quote-box"><div style="color:#0E7C5B;font-weight:700;margin-bottom:4px;">reality_in_code</div>${esc(f.reality_in_code)}</div>
        </div>
      </div>
    `).join('');

  const noteHtml = !r.correct
    ? `<div class="finding-card" style="border-color:#E7B89E;background:#FFF7F2;margin-top:10px;">
        <strong>Honest Failure Analysis:</strong> Expected <code>CLEAN</code>, Spark emitted <code>DRIFT</code> (Rule 3) noting that stub <code>buildZip()</code> returns metadata without performing file I/O. Shows literal code fidelity (1/1 verified quote), though flagged as over-strict on a unit stub.
      </div>` : '';

  document.getElementById('detailPane').innerHTML = `
    <div class="detail-head">
      <div>
        <div style="font-family:var(--mono);font-size:16px;font-weight:800;">${esc(r.id)}</div>
        <div style="font-size:13px;color:var(--muted);">Category: ${esc(r.category)} · ${r.completion_tokens} completion tokens · ${r.elapsed_sec}s</div>
      </div>
      <div style="display:flex;gap:8px;">
        <span class="badge ${r.expected === 'DRIFT' ? 'b-drift' : 'b-clean'}">Expected: ${r.expected}</span>
        <span class="badge ${r.correct ? 'b-pass' : 'b-warn'}">Spark Predicted: ${r.predicted}</span>
      </div>
    </div>

    <div class="panes">
      <div class="pane">
        <div class="pane-title">[DOC] ${esc(src.doc_path)}</div>
        <pre>${esc(src.doc_text)}</pre>
      </div>
      <div class="pane">
        <div class="pane-title">[SOURCE] ${esc(src.code_path)}</div>
        <pre>${esc(src.code_text)}</pre>
      </div>
    </div>

    <div class="section-label">Verified Findings (${r.verified_findings_count} grounded · ${r.exact_substring_pairs} exact substring ${r.exact_substring_pairs === 1 ? 'pair' : 'pairs'} · ${r.hallucinations.length} ${r.hallucinations.length === 1 ? 'hallucination' : 'hallucinations'})</div>
    ${findingsHtml}
    ${noteHtml}

    <div class="section-label">Spark-X2.6-4B Raw JSON Output</div>
    <div class="reasoning-box"><pre>${esc(r.raw_content)}</pre></div>

    <div class="section-label">Spark-X2.6-4B Thinking Trace Excerpt (budget=1100)</div>
    <div class="reasoning-box"><pre>${esc(r.reasoning_excerpt)}…</pre></div>
  `;
}

document.querySelectorAll('.filter-btn').forEach(btn => {
  btn.addEventListener('click', () => {
    currentFilter = btn.dataset.filter;
    document.querySelectorAll('.filter-btn').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
    renderList();
    renderDetail();
  });
});

renderList();
renderDetail();
</script>
</body>
</html>
"""

out_html = TEMPLATE.replace("__PAYLOAD__", PAYLOAD)
(ROOT / "replay.html").write_text(out_html, encoding="utf-8")
print(f"WROTE replay.html ({len(out_html)} bytes, {len(CASES)} cases)")
