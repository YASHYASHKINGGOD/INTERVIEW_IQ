"""
Analysis UI server — serves a local browser UI to run and review the InterviewIQ
agent pipeline on a transcript file.

Usage:
  python -m app analysis-ui --transcript sessions/20260403_.../assemblyai_v2/transcript_english_dummy.txt
  Then open http://127.0.0.1:8766 in your browser.
"""
from __future__ import annotations

import asyncio
import json
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from app.agents.pipeline import load_utterances_from_text_transcript, run_pipeline


# ---------------------------------------------------------------------------
# State
# ---------------------------------------------------------------------------

class AnalysisState:
    def __init__(self, transcript_path: Path) -> None:
        self.transcript_path = transcript_path
        self.status: str = "idle"           # idle | running | done | error
        self.report: dict | None = None
        self.error: str = ""
        self.role: str = ""
        self.company: str = ""
        self.candidate_speaker: str = "A"
        self._lock = threading.Lock()

    def to_status_json(self) -> dict:
        with self._lock:
            return {
                "status": self.status,
                "error": self.error,
                "role": self.role,
                "company": self.company,
                "candidate_speaker": self.candidate_speaker,
                "transcript": str(self.transcript_path),
            }

    def set_running(self, role: str, company: str, candidate_speaker: str) -> None:
        with self._lock:
            self.status = "running"
            self.role = role
            self.company = company
            self.candidate_speaker = candidate_speaker
            self.error = ""
            self.report = None

    def set_done(self, report: dict) -> None:
        with self._lock:
            self.status = "done"
            self.report = report

    def set_error(self, msg: str) -> None:
        with self._lock:
            self.status = "error"
            self.error = msg


_state: AnalysisState | None = None


# ---------------------------------------------------------------------------
# Analysis worker
# ---------------------------------------------------------------------------

def _run_analysis_worker(role: str, company: str, candidate_speaker: str) -> None:
    assert _state is not None
    try:
        utterances = load_utterances_from_text_transcript(_state.transcript_path)
        all_speakers = sorted({u.speaker for u in utterances})
        speaker_map: dict[str, str] = {candidate_speaker.upper(): "candidate"}
        for s in all_speakers:
            if s != candidate_speaker.upper():
                speaker_map[s] = "interviewer"

        report = asyncio.run(run_pipeline(
            utterances=utterances,
            speaker_map=speaker_map,
            session_id=_state.transcript_path.parent.parent.name,
            role=role,
            company=company,
        ))
        _state.set_done(report.model_dump())
    except Exception as exc:
        _state.set_error(str(exc))


# ---------------------------------------------------------------------------
# HTTP handler
# ---------------------------------------------------------------------------

class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt: str, *args: Any) -> None:
        pass  # suppress request logs

    def _send_json(self, data: Any, status: int = 200) -> None:
        body = json.dumps(data, default=str).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_html(self, html: str) -> None:
        body = html.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/":
            self._send_html(_HTML)
        elif parsed.path == "/api/status":
            assert _state is not None
            self._send_json(_state.to_status_json())
        elif parsed.path == "/api/report":
            assert _state is not None
            with _state._lock:
                if _state.report:
                    self._send_json(_state.report)
                else:
                    self._send_json({"error": "No report available"}, 404)
        else:
            self.send_response(404)
            self.end_headers()

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/api/analyze":
            length = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(length)
            try:
                params = json.loads(body)
            except Exception:
                params = {}

            assert _state is not None
            with _state._lock:
                if _state.status == "running":
                    self._send_json({"error": "Analysis already running"}, 409)
                    return

            role = str(params.get("role", "")).strip()
            company = str(params.get("company", "")).strip()
            candidate_speaker = str(params.get("candidate_speaker", "A")).strip().upper() or "A"

            _state.set_running(role, company, candidate_speaker)
            t = threading.Thread(
                target=_run_analysis_worker,
                args=(role, company, candidate_speaker),
                daemon=True,
            )
            t.start()
            self._send_json({"ok": True})
        else:
            self.send_response(404)
            self.end_headers()


# ---------------------------------------------------------------------------
# HTML UI
# ---------------------------------------------------------------------------

_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>InterviewIQ — Analysis</title>
<style>
  :root {
    --bg: #0f0f13;
    --surface: #1a1a22;
    --border: #2e2e3a;
    --accent: #7c6af7;
    --accent-dim: #3d3566;
    --text: #e8e8f0;
    --text-dim: #888899;
    --green: #4ade80;
    --yellow: #facc15;
    --orange: #fb923c;
    --red: #f87171;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { background: var(--bg); color: var(--text); font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; font-size: 14px; min-height: 100vh; }

  .header { padding: 20px 32px; border-bottom: 1px solid var(--border); display: flex; align-items: center; gap: 12px; }
  .logo { font-size: 18px; font-weight: 700; color: var(--accent); }
  .badge { background: var(--accent-dim); color: var(--accent); font-size: 11px; padding: 2px 8px; border-radius: 4px; font-weight: 600; }

  .layout { display: grid; grid-template-columns: 320px 1fr; height: calc(100vh - 57px); }

  .sidebar { border-right: 1px solid var(--border); padding: 24px; display: flex; flex-direction: column; gap: 20px; overflow-y: auto; }
  .sidebar h3 { font-size: 11px; font-weight: 600; color: var(--text-dim); text-transform: uppercase; letter-spacing: 0.08em; margin-bottom: 4px; }

  .field { display: flex; flex-direction: column; gap: 6px; }
  .field label { font-size: 12px; color: var(--text-dim); font-weight: 500; }
  .field input, .field select {
    background: var(--surface); border: 1px solid var(--border); color: var(--text);
    padding: 8px 12px; border-radius: 6px; font-size: 13px; outline: none; width: 100%;
  }
  .field input:focus, .field select:focus { border-color: var(--accent); }

  .transcript-info { background: var(--surface); border: 1px solid var(--border); border-radius: 6px; padding: 10px 12px; }
  .transcript-info .label { font-size: 11px; color: var(--text-dim); margin-bottom: 4px; }
  .transcript-info .path { font-size: 11px; color: var(--text); word-break: break-all; }

  .btn {
    background: var(--accent); color: #fff; border: none; padding: 10px 16px;
    border-radius: 6px; font-size: 13px; font-weight: 600; cursor: pointer; width: 100%;
  }
  .btn:hover { opacity: 0.9; }
  .btn:disabled { opacity: 0.4; cursor: not-allowed; }
  .btn-secondary { background: var(--surface); color: var(--text); border: 1px solid var(--border); }

  .status-pill {
    display: inline-flex; align-items: center; gap: 6px;
    font-size: 12px; font-weight: 500; padding: 4px 10px;
    border-radius: 20px; background: var(--surface); border: 1px solid var(--border);
  }
  .dot { width: 7px; height: 7px; border-radius: 50%; background: var(--text-dim); }
  .dot.running { background: var(--yellow); animation: pulse 1s infinite; }
  .dot.done { background: var(--green); }
  .dot.error { background: var(--red); }
  @keyframes pulse { 0%,100% { opacity: 1; } 50% { opacity: 0.4; } }

  .main { overflow-y: auto; padding: 32px; }

  .empty-state { display: flex; flex-direction: column; align-items: center; justify-content: center; height: 100%; gap: 16px; color: var(--text-dim); text-align: center; }
  .empty-state .icon { font-size: 48px; opacity: 0.3; }
  .empty-state p { font-size: 15px; }

  .spinner { width: 36px; height: 36px; border: 3px solid var(--border); border-top-color: var(--accent); border-radius: 50%; animation: spin 0.8s linear infinite; }
  @keyframes spin { to { transform: rotate(360deg); } }

  .scorecard { display: grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr)); gap: 12px; margin-bottom: 28px; }
  .score-card { background: var(--surface); border: 1px solid var(--border); border-radius: 10px; padding: 16px; text-align: center; }
  .score-card .num { font-size: 32px; font-weight: 700; }
  .score-card .lbl { font-size: 11px; color: var(--text-dim); margin-top: 2px; text-transform: uppercase; letter-spacing: 0.05em; }
  .score-card.overall .num { color: var(--accent); font-size: 42px; }

  .universal { display: flex; gap: 10px; flex-wrap: wrap; margin-bottom: 28px; }
  .u-pill { background: var(--surface); border: 1px solid var(--border); border-radius: 20px; padding: 5px 12px; font-size: 12px; }
  .u-pill .u-val { color: var(--accent); font-weight: 600; margin-left: 4px; }

  .section-title { font-size: 13px; font-weight: 600; color: var(--text-dim); text-transform: uppercase; letter-spacing: 0.07em; margin-bottom: 12px; }

  .insight-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; margin-bottom: 28px; }
  .insight-box { background: var(--surface); border: 1px solid var(--border); border-radius: 10px; padding: 16px; }
  .insight-box h4 { font-size: 12px; color: var(--text-dim); margin-bottom: 10px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.06em; }
  .insight-box ul { list-style: none; display: flex; flex-direction: column; gap: 6px; }
  .insight-box li { font-size: 13px; display: flex; gap: 8px; }
  .insight-box li::before { content: "•"; color: var(--accent); flex-shrink: 0; }

  .questions { display: flex; flex-direction: column; gap: 12px; }
  .q-card { background: var(--surface); border: 1px solid var(--border); border-radius: 10px; overflow: hidden; }
  .q-header { display: flex; align-items: center; gap: 10px; padding: 14px 16px; cursor: pointer; }
  .q-header:hover { background: rgba(255,255,255,0.03); }
  .q-score { font-size: 18px; font-weight: 700; min-width: 44px; text-align: center; }
  .q-info { flex: 1; }
  .q-question { font-size: 13px; font-weight: 500; margin-bottom: 3px; }
  .q-meta { font-size: 11px; color: var(--text-dim); }
  .q-label { font-size: 11px; font-weight: 600; padding: 2px 8px; border-radius: 4px; }

  .q-body { border-top: 1px solid var(--border); padding: 16px; display: none; }
  .q-body.open { display: block; }
  .q-section { margin-bottom: 14px; }
  .q-section h5 { font-size: 11px; color: var(--text-dim); text-transform: uppercase; letter-spacing: 0.06em; margin-bottom: 7px; }
  .q-section ul { list-style: none; display: flex; flex-direction: column; gap: 5px; }
  .q-section li { font-size: 13px; display: flex; gap: 8px; line-height: 1.4; }
  .q-section li.good::before { content: "✓"; color: var(--green); flex-shrink: 0; }
  .q-section li.bad::before { content: "✗"; color: var(--red); flex-shrink: 0; }
  .rewrite { background: #1e1e2e; border-left: 3px solid var(--accent); padding: 10px 12px; border-radius: 0 6px 6px 0; font-size: 13px; line-height: 1.5; color: var(--text-dim); }

  .cuscm { display: grid; grid-template-columns: repeat(5, 1fr); gap: 8px; margin-top: 8px; }
  .cuscm-item { text-align: center; background: var(--bg); border-radius: 6px; padding: 8px 4px; }
  .cuscm-item .cv { font-size: 16px; font-weight: 700; color: var(--accent); }
  .cuscm-item .cl { font-size: 10px; color: var(--text-dim); margin-top: 2px; }

  .warnings { background: #1f1a0f; border: 1px solid #4a3a10; border-radius: 8px; padding: 12px 16px; margin-bottom: 20px; }
  .warnings h4 { color: var(--yellow); font-size: 12px; margin-bottom: 6px; }
  .warnings li { font-size: 12px; color: #d4b35a; margin-left: 14px; }

  .score-strong { color: var(--green); }
  .score-good { color: #60cbff; }
  .score-needs { color: var(--orange); }
  .score-weak { color: var(--red); }
  .label-strong { background: rgba(74,222,128,0.15); color: var(--green); }
  .label-good { background: rgba(96,203,255,0.15); color: #60cbff; }
  .label-needs { background: rgba(251,146,60,0.15); color: var(--orange); }
  .label-weak { background: rgba(248,113,113,0.15); color: var(--red); }

  .chevron { color: var(--text-dim); transition: transform 0.2s; }
  .chevron.open { transform: rotate(180deg); }

  .error-box { background: #1f1010; border: 1px solid #5a1a1a; border-radius: 8px; padding: 16px; color: var(--red); font-size: 13px; }
</style>
</head>
<body>
<div class="header">
  <span class="logo">InterviewIQ</span>
  <span class="badge">Analysis</span>
  <span style="flex:1"></span>
  <span class="status-pill" id="statusPill">
    <span class="dot" id="statusDot"></span>
    <span id="statusText">Idle</span>
  </span>
</div>

<div class="layout">
  <div class="sidebar">
    <div>
      <h3>Transcript</h3>
      <div class="transcript-info">
        <div class="label">File</div>
        <div class="path" id="transcriptPath">—</div>
      </div>
    </div>

    <div>
      <h3>Context</h3>
      <div class="field">
        <label>Role</label>
        <input type="text" id="roleInput" placeholder="e.g. Senior Product Manager" />
      </div>
      <div class="field">
        <label>Company</label>
        <input type="text" id="companyInput" placeholder="e.g. Flipkart" />
      </div>
      <div class="field">
        <label>Candidate speaker label</label>
        <select id="speakerInput">
          <option value="A">A</option>
          <option value="B">B</option>
        </select>
      </div>
    </div>

    <button class="btn" id="analyzeBtn" onclick="startAnalysis()">Run Analysis</button>
  </div>

  <div class="main" id="main">
    <div class="empty-state" id="emptyState">
      <div class="icon">📋</div>
      <p>Set context on the left and click<br><strong>Run Analysis</strong> to start.</p>
    </div>
    <div id="loadingState" style="display:none; display:flex; flex-direction:column; align-items:center; justify-content:center; height:100%; gap:16px; color:var(--text-dim);">
      <div class="spinner"></div>
      <p>Running agent pipeline…</p>
      <p style="font-size:12px; color:var(--text-dim);">Segmenting → Classifying → Analysing → Aggregating</p>
    </div>
    <div id="reportContent" style="display:none;"></div>
    <div id="errorState" style="display:none; padding:32px;"></div>
  </div>
</div>

<script>
let currentStatus = 'idle';

function scoreClass(score) {
  if (score >= 80) return 'score-strong';
  if (score >= 60) return 'score-good';
  if (score >= 40) return 'score-needs';
  return 'score-weak';
}
function labelClass(label) {
  const map = {'Strong':'label-strong','Good':'label-good','Needs work':'label-needs','Weak':'label-weak','Critical gap':'label-weak'};
  return map[label] || 'label-needs';
}

async function startAnalysis() {
  const role = document.getElementById('roleInput').value.trim();
  const company = document.getElementById('companyInput').value.trim();
  const speaker = document.getElementById('speakerInput').value;

  const btn = document.getElementById('analyzeBtn');
  btn.disabled = true;

  const res = await fetch('/api/analyze', {
    method: 'POST',
    headers: {'Content-Type':'application/json'},
    body: JSON.stringify({role, company, candidate_speaker: speaker})
  });
  if (!res.ok) {
    const err = await res.json();
    alert(err.error || 'Failed to start analysis');
    btn.disabled = false;
    return;
  }
  showLoading();
  pollStatus();
}

function showLoading() {
  document.getElementById('emptyState').style.display = 'none';
  document.getElementById('loadingState').style.display = 'flex';
  document.getElementById('reportContent').style.display = 'none';
  document.getElementById('errorState').style.display = 'none';
}

async function pollStatus() {
  const res = await fetch('/api/status');
  const data = await res.json();
  updateStatusPill(data.status);

  if (data.status === 'running') {
    setTimeout(pollStatus, 1500);
    return;
  }

  document.getElementById('analyzeBtn').disabled = false;

  if (data.status === 'done') {
    const r = await fetch('/api/report');
    const report = await r.json();
    renderReport(report);
  } else if (data.status === 'error') {
    showError(data.error);
  }
}

function updateStatusPill(status) {
  const dot = document.getElementById('statusDot');
  const text = document.getElementById('statusText');
  dot.className = 'dot ' + status;
  const labels = {idle:'Idle', running:'Analysing…', done:'Done', error:'Error'};
  text.textContent = labels[status] || status;
}

function showError(msg) {
  document.getElementById('loadingState').style.display = 'none';
  const el = document.getElementById('errorState');
  el.style.display = 'block';
  el.innerHTML = `<div class="error-box"><strong>Analysis failed</strong><br><br>${escHtml(msg)}</div>`;
}

function escHtml(s) {
  return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
}

function toggleCard(id) {
  const body = document.getElementById('body-' + id);
  const chevron = document.getElementById('chevron-' + id);
  const isOpen = body.classList.contains('open');
  body.classList.toggle('open', !isOpen);
  chevron.classList.toggle('open', !isOpen);
}

function renderReport(report) {
  document.getElementById('loadingState').style.display = 'none';
  document.getElementById('emptyState').style.display = 'none';
  const el = document.getElementById('reportContent');
  el.style.display = 'block';

  const o = report.overall;
  const warnings = report.analysis_warnings || [];

  let html = '';

  if (warnings.length) {
    html += `<div class="warnings"><h4>⚠ Warnings</h4><ul>${warnings.map(w=>`<li>${escHtml(w)}</li>`).join('')}</ul></div>`;
  }

  // Overall scorecard
  const us = o.universal_scores;
  html += `<div class="scorecard">
    <div class="score-card overall">
      <div class="num">${o.overall_score}</div>
      <div class="lbl">Overall Score</div>
    </div>
    <div class="score-card"><div class="num ${scoreClass(us.clarity*20)}">${us.clarity}/5</div><div class="lbl">Clarity</div></div>
    <div class="score-card"><div class="num ${scoreClass(us.structure*20)}">${us.structure}/5</div><div class="lbl">Structure</div></div>
    <div class="score-card"><div class="num ${scoreClass(us.specificity*20)}">${us.specificity}/5</div><div class="lbl">Specificity</div></div>
    <div class="score-card"><div class="num ${scoreClass(us.confidence*20)}">${us.confidence}/5</div><div class="lbl">Confidence</div></div>
    <div class="score-card"><div class="num ${scoreClass(us.conciseness*20)}">${us.conciseness}/5</div><div class="lbl">Conciseness</div></div>
  </div>`;

  // Talk time
  const tt = o.talk_time_ratio || {};
  const candidatePct = Math.round((tt.candidate || 0.5) * 100);
  html += `<div style="margin-bottom:28px;">
    <div class="section-title">Talk Time</div>
    <div style="background:var(--surface);border:1px solid var(--border);border-radius:8px;padding:12px 16px;display:flex;align-items:center;gap:16px;">
      <div style="flex:1;">
        <div style="height:8px;border-radius:4px;background:var(--border);overflow:hidden;">
          <div style="height:100%;width:${candidatePct}%;background:var(--accent);border-radius:4px;"></div>
        </div>
      </div>
      <div style="font-size:12px;color:var(--text-dim);white-space:nowrap;">You <strong style="color:var(--text)">${candidatePct}%</strong></div>
    </div>
  </div>`;

  // Strengths & gaps
  html += `<div class="section-title">Highlights</div>
  <div class="insight-grid">
    <div class="insight-box">
      <h4>Top Strengths</h4>
      <ul>${(o.top_strengths||[]).map(s=>`<li>${escHtml(s)}</li>`).join('')}</ul>
    </div>
    <div class="insight-box">
      <h4>Top Gaps</h4>
      <ul>${(o.top_gaps||[]).map(g=>`<li>${escHtml(g)}</li>`).join('')}</ul>
    </div>
  </div>
  <div class="insight-box" style="margin-bottom:28px;">
    <h4>Improvement Priorities</h4>
    <ul>${(o.improvement_priorities||[]).map((p,i)=>`<li><strong>${i+1}.</strong> ${escHtml(p)}</li>`).join('')}</ul>
  </div>`;

  // Per-question cards
  html += `<div class="section-title">Question Breakdown</div>
  <div class="questions">`;

  for (const q of (report.questions || [])) {
    const sc = scoreClass(q.score);
    const lc = labelClass(q.score_label);
    const typeLabel = q.question_type.replace('_',' ');
    const subtype = q.product_case_subtype ? ` · ${q.product_case_subtype.replace(/_/g,' ')}` : '';

    let bodyHtml = '';

    if (q.what_was_good?.length) {
      bodyHtml += `<div class="q-section"><h5>What worked</h5><ul>${q.what_was_good.map(x=>`<li class="good">${escHtml(x)}</li>`).join('')}</ul></div>`;
    }
    if (q.what_was_missing?.length) {
      bodyHtml += `<div class="q-section"><h5>What was missing</h5><ul>${q.what_was_missing.map(x=>`<li class="bad">${escHtml(x)}</li>`).join('')}</ul></div>`;
    }

    // CUSCM framework scores
    if (q.framework_scores) {
      const fs = q.framework_scores;
      bodyHtml += `<div class="q-section"><h5>CUSCM Framework</h5>
        <div class="cuscm">
          <div class="cuscm-item"><div class="cv">${fs.clarify}</div><div class="cl">Clarify</div></div>
          <div class="cuscm-item"><div class="cv">${fs.user}</div><div class="cl">User</div></div>
          <div class="cuscm-item"><div class="cv">${fs.solutions}</div><div class="cl">Solutions</div></div>
          <div class="cuscm-item"><div class="cv">${fs.criteria_and_prioritise}</div><div class="cl">Criteria</div></div>
          <div class="cuscm-item"><div class="cv">${fs.metrics}</div><div class="cl">Metrics</div></div>
        </div>
      </div>`;
    }

    if (q.rewrite_suggestion) {
      bodyHtml += `<div class="q-section"><h5>Suggestion</h5><div class="rewrite">${escHtml(q.rewrite_suggestion)}</div></div>`;
    }

    html += `<div class="q-card">
      <div class="q-header" onclick="toggleCard(${q.thread_id})">
        <div class="q-score ${sc}">${q.score}</div>
        <div class="q-info">
          <div class="q-question">${escHtml(q.question_text)}</div>
          <div class="q-meta">${typeLabel}${subtype}</div>
        </div>
        <span class="q-label ${lc}">${q.score_label}</span>
        <span class="chevron" id="chevron-${q.thread_id}">▼</span>
      </div>
      <div class="q-body" id="body-${q.thread_id}">${bodyHtml}</div>
    </div>`;
  }

  html += `</div>`;
  el.innerHTML = html;
}

async function init() {
  const res = await fetch('/api/status');
  const data = await res.json();
  document.getElementById('transcriptPath').textContent = data.transcript || '—';
  document.getElementById('roleInput').value = data.role || '';
  document.getElementById('companyInput').value = data.company || '';
  updateStatusPill(data.status);

  if (data.status === 'running') {
    showLoading();
    pollStatus();
  } else if (data.status === 'done') {
    const r = await fetch('/api/report');
    if (r.ok) {
      const report = await r.json();
      renderReport(report);
    }
  } else if (data.status === 'error') {
    showError(data.error);
  }
}

init();
</script>
</body>
</html>"""


# ---------------------------------------------------------------------------
# Server entry point
# ---------------------------------------------------------------------------

def start_analysis_ui(
    transcript_path: Path,
    *,
    host: str = "127.0.0.1",
    port: int = 8766,
    role: str = "",
    company: str = "",
) -> None:
    global _state
    _state = AnalysisState(transcript_path)
    _state.role = role
    _state.company = company

    server = ThreadingHTTPServer((host, port), Handler)
    url = f"http://{host}:{port}"
    print(f"InterviewIQ Analysis UI running at {url}")
    print(f"Transcript: {transcript_path}")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
