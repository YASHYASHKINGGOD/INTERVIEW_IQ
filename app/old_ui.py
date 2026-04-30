from __future__ import annotations

import json
import mimetypes
import threading
from dataclasses import dataclass, field
from datetime import datetime
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, quote, urlparse

from app.config import Settings
from app.recording import list_input_devices, record_session
from app.session_store import SessionStore
from app.transcription import process_session_transcription
from app.utils import to_iso8601, utc_now


HTML = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Interview Flow Panel</title>
  <style>
    :root {
      --ink: #102127;
      --ink-soft: #1f363c;
      --muted: #57676d;
      --muted-soft: #718188;
      --line: rgba(16, 33, 39, 0.1);
      --line-strong: rgba(16, 33, 39, 0.16);
      --panel: rgba(255, 255, 255, 0.84);
      --panel-strong: rgba(255, 255, 255, 0.96);
      --accent: #0d8a73;
      --accent-strong: #0d6758;
      --accent-soft: #daf7ef;
      --warn: #b35c00;
      --warn-soft: #fff0db;
      --error: #b52f2f;
      --error-soft: #ffe3e3;
      --shadow: 0 28px 80px rgba(16, 33, 39, 0.12);
      --shadow-tight: 0 14px 30px rgba(16, 33, 39, 0.08);
    }

    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: "Avenir Next", "Segoe UI", sans-serif;
      color: var(--ink);
      background:
        radial-gradient(circle at top left, rgba(13, 138, 115, 0.16), transparent 24%),
        radial-gradient(circle at top right, rgba(247, 190, 113, 0.2), transparent 21%),
        radial-gradient(circle at 50% 55%, rgba(13, 103, 88, 0.08), transparent 34%),
        linear-gradient(180deg, #f7f2e4 0%, #eef7f4 48%, #f6fafc 100%);
      min-height: 100vh;
      position: relative;
    }

    body::before {
      content: "";
      position: fixed;
      inset: 0;
      background:
        linear-gradient(115deg, rgba(255, 255, 255, 0.16), transparent 32%),
        linear-gradient(300deg, rgba(255, 255, 255, 0.1), transparent 36%);
      pointer-events: none;
    }

    .shell {
      max-width: 1180px;
      margin: 0 auto;
      padding: 30px 20px 56px;
      position: relative;
    }

    .hero {
      display: grid;
      grid-template-columns: minmax(0, 1.35fr) minmax(240px, 0.8fr);
      gap: 24px;
      margin-bottom: 24px;
      padding: 30px;
      border-radius: 32px;
      background:
        linear-gradient(145deg, rgba(255, 255, 255, 0.9), rgba(244, 249, 246, 0.76)),
        rgba(255, 255, 255, 0.72);
      border: 1px solid var(--line-strong);
      box-shadow: var(--shadow);
      backdrop-filter: blur(14px);
      overflow: hidden;
      position: relative;
    }

    .hero::before,
    .hero::after {
      content: "";
      position: absolute;
      border-radius: 999px;
      opacity: 0.5;
      pointer-events: none;
    }

    .hero::before {
      width: 280px;
      height: 280px;
      right: -120px;
      top: -120px;
      background: radial-gradient(circle, rgba(13, 138, 115, 0.22), transparent 68%);
    }

    .hero::after {
      width: 220px;
      height: 220px;
      left: -80px;
      bottom: -120px;
      background: radial-gradient(circle, rgba(247, 190, 113, 0.18), transparent 70%);
    }

    .hero-copy,
    .hero-note {
      position: relative;
      z-index: 1;
    }

    .hero-copy {
      display: grid;
      gap: 14px;
    }

    .eyebrow {
      display: inline-flex;
      align-items: center;
      gap: 8px;
      padding: 8px 12px;
      width: fit-content;
      border-radius: 999px;
      background: rgba(255, 255, 255, 0.72);
      border: 1px solid var(--line);
      font-size: 13px;
      letter-spacing: 0.08em;
      text-transform: uppercase;
      color: var(--muted);
    }

    .eyebrow::before {
      content: "";
      width: 8px;
      height: 8px;
      border-radius: 999px;
      background: linear-gradient(135deg, var(--accent), #74bda9);
      box-shadow: 0 0 0 6px rgba(13, 138, 115, 0.12);
    }

    h1 {
      margin: 0;
      font-size: clamp(2.4rem, 5vw, 4.2rem);
      line-height: 0.94;
      max-width: 11ch;
      letter-spacing: -0.05em;
    }

    .subhead {
      margin: 0;
      max-width: 58ch;
      color: var(--muted);
      font-size: 1.04rem;
      line-height: 1.7;
    }

    .hero-note {
      align-self: end;
      display: grid;
      gap: 14px;
      padding: 20px;
      border-radius: 24px;
      background: rgba(16, 33, 39, 0.04);
      border: 1px solid rgba(16, 33, 39, 0.08);
      box-shadow: var(--shadow-tight);
    }

    .hero-note h3 {
      margin: 0;
      font-size: 1.2rem;
      line-height: 1.2;
    }

    .hero-points {
      margin: 0;
      padding: 0;
      list-style: none;
      display: grid;
      gap: 12px;
    }

    .hero-points li {
      display: grid;
      gap: 4px;
      padding-left: 18px;
      position: relative;
      color: var(--ink-soft);
      line-height: 1.5;
    }

    .hero-points li::before {
      content: "";
      position: absolute;
      left: 0;
      top: 0.55rem;
      width: 8px;
      height: 8px;
      border-radius: 999px;
      background: linear-gradient(135deg, var(--accent), #89cbb9);
    }

    .grid {
      display: grid;
      grid-template-columns: minmax(0, 1.3fr) minmax(320px, 0.9fr);
      gap: 20px;
      align-items: start;
    }

    .card {
      background:
        linear-gradient(180deg, rgba(255, 255, 255, 0.94), rgba(247, 252, 250, 0.82)),
        var(--panel);
      border: 1px solid var(--line-strong);
      border-radius: 28px;
      box-shadow: var(--shadow);
      padding: 22px;
      backdrop-filter: blur(14px);
      position: relative;
      overflow: hidden;
    }

    .card::before {
      content: "";
      position: absolute;
      inset: 0 auto auto 0;
      width: 100%;
      height: 1px;
      background: linear-gradient(90deg, rgba(255, 255, 255, 0.85), transparent 72%);
    }

    .status-card {
      padding: 24px;
    }

    .status-card::after,
    .control-card::after {
      content: "";
      position: absolute;
      inset: 0 auto auto 0;
      width: 100%;
      height: 5px;
      background: linear-gradient(90deg, rgba(13, 138, 115, 0.92), rgba(247, 190, 113, 0.82));
      opacity: 0.92;
    }

    .control-card {
      background:
        linear-gradient(180deg, rgba(255, 255, 255, 0.98), rgba(251, 247, 241, 0.92)),
        var(--panel-strong);
    }

    .phase-pill {
      display: inline-flex;
      align-items: center;
      gap: 8px;
      padding: 8px 12px;
      border-radius: 999px;
      font-weight: 700;
      font-size: 13px;
      letter-spacing: 0.04em;
      text-transform: uppercase;
      background: var(--accent-soft);
      color: var(--accent);
      border: 1px solid rgba(13, 138, 115, 0.16);
      box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.85);
    }

    .phase-pill::before {
      content: "";
      width: 8px;
      height: 8px;
      border-radius: 999px;
      background: currentColor;
      opacity: 0.7;
    }

    .phase-pill.warn {
      background: var(--warn-soft);
      color: var(--warn);
      border-color: rgba(179, 92, 0, 0.16);
    }

    .phase-pill.error {
      background: var(--error-soft);
      color: var(--error);
      border-color: rgba(181, 47, 47, 0.14);
    }

    .status-card h2 {
      margin: 16px 0 10px;
      font-size: clamp(1.7rem, 3vw, 2.6rem);
      line-height: 1.02;
      letter-spacing: -0.04em;
    }

    .lead {
      color: var(--muted);
      line-height: 1.7;
      margin: 0 0 20px;
    }

    .next-step {
      display: grid;
      gap: 8px;
      padding: 18px;
      border-radius: 20px;
      background: rgba(255, 255, 255, 0.88);
      border: 1px solid var(--line-strong);
      margin-bottom: 18px;
      box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.82);
    }

    .next-step strong {
      font-size: 1.03rem;
    }

    .meta {
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 14px;
      margin-top: 16px;
    }

    .meta-item {
      padding: 16px;
      border-radius: 20px;
      background: rgba(255, 255, 255, 0.78);
      border: 1px solid var(--line);
      box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.82);
    }

    .meta-item span {
      display: block;
      color: var(--muted);
      font-size: 12px;
      text-transform: uppercase;
      letter-spacing: 0.08em;
      margin-bottom: 6px;
    }

    .meta-item strong {
      word-break: break-word;
      font-size: 1.05rem;
      line-height: 1.35;
    }

    form {
      display: grid;
      gap: 14px;
      margin-bottom: 18px;
    }

    label {
      display: grid;
      gap: 8px;
    }

    .panel-head,
    .section-head {
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      gap: 16px;
    }

    .panel-head {
      margin-bottom: 18px;
    }

    .panel-head h3,
    .section-head h3 {
      margin: 6px 0 0;
      font-size: 1.24rem;
      letter-spacing: -0.03em;
    }

    .section-kicker {
      display: inline-flex;
      align-items: center;
      gap: 8px;
      color: var(--muted-soft);
      font-size: 12px;
      font-weight: 700;
      letter-spacing: 0.1em;
      text-transform: uppercase;
    }

    .section-kicker::before {
      content: "";
      width: 8px;
      height: 8px;
      border-radius: 999px;
      background: rgba(13, 138, 115, 0.5);
    }

    .status-chip {
      flex-shrink: 0;
      padding: 9px 12px;
      border-radius: 999px;
      border: 1px solid var(--line);
      background: rgba(255, 255, 255, 0.9);
      color: var(--muted);
      font-size: 0.9rem;
      line-height: 1;
      box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.82);
    }

    .section-copy {
      margin: 6px 0 0;
      color: var(--muted-soft);
      font-size: 0.94rem;
      line-height: 1.5;
      text-align: right;
      max-width: 22ch;
    }

    .field {
      display: grid;
      gap: 8px;
    }

    .field-label {
      color: var(--ink);
      font-weight: 700;
      font-size: 0.98rem;
    }

    .form-split {
      display: grid;
      grid-template-columns: minmax(0, 1.4fr) minmax(140px, 0.7fr);
      gap: 12px;
    }

    input, select {
      width: 100%;
      padding: 14px 15px;
      border-radius: 16px;
      border: 1px solid var(--line-strong);
      background: rgba(255, 255, 255, 0.92);
      color: var(--ink);
      font: inherit;
      box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.9);
      transition: border-color 120ms ease, box-shadow 120ms ease, background 120ms ease;
    }

    input:focus,
    select:focus {
      outline: none;
      border-color: rgba(13, 138, 115, 0.34);
      box-shadow: 0 0 0 4px rgba(13, 138, 115, 0.12);
    }

    .action-stack {
      display: grid;
      gap: 12px;
      margin-bottom: 16px;
    }

    .button-row {
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 10px;
    }

    button {
      appearance: none;
      border: none;
      border-radius: 999px;
      min-height: 52px;
      padding: 13px 18px;
      font: inherit;
      font-weight: 700;
      font-size: 1rem;
      cursor: pointer;
      transition: transform 120ms ease, opacity 120ms ease, box-shadow 120ms ease, border-color 120ms ease;
      display: inline-flex;
      align-items: center;
      justify-content: center;
    }

    button:hover:enabled {
      transform: translateY(-1px);
    }

    button:disabled {
      opacity: 0.45;
      cursor: not-allowed;
      transform: none;
    }

    .primary {
      background: linear-gradient(135deg, var(--ink), var(--accent-strong));
      color: white;
      box-shadow: 0 16px 28px rgba(13, 103, 88, 0.24);
    }

    .secondary {
      background: rgba(255, 255, 255, 0.94);
      color: var(--ink);
      border: 1px solid var(--line-strong);
      box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.92);
    }

    .danger {
      background: linear-gradient(135deg, #d7867f, #c8645e);
      color: white;
      box-shadow: 0 14px 24px rgba(200, 100, 94, 0.18);
    }

    button:focus-visible {
      outline: none;
      box-shadow: 0 0 0 4px rgba(13, 138, 115, 0.14);
    }

    .checklist {
      display: grid;
      gap: 10px;
      margin: 0;
      padding: 0;
      list-style: none;
    }

    .section-head + .checklist {
      margin-top: 14px;
    }

    .checklist li {
      display: grid;
      gap: 4px;
      padding: 14px 16px 14px 18px;
      border-radius: 18px;
      background: rgba(255, 255, 255, 0.82);
      border: 1px solid var(--line);
      position: relative;
      box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.88);
    }

    .checklist li::before {
      content: "";
      position: absolute;
      left: 12px;
      top: 18px;
      width: 6px;
      height: 6px;
      border-radius: 999px;
      background: var(--accent);
    }

    .checklist strong {
      font-size: 0.98rem;
      padding-left: 10px;
    }

    .checklist span {
      padding-left: 10px;
      color: var(--muted);
      line-height: 1.55;
    }

    .logs {
      min-height: 260px;
      max-height: 420px;
      overflow: auto;
      margin: 14px 0 0;
      padding: 16px;
      border-radius: 20px;
      background: linear-gradient(180deg, #14242b 0%, #19333b 100%);
      color: #d8efe8;
      border: 1px solid rgba(216, 239, 232, 0.08);
      box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.04);
      font: 13px/1.5 "SFMono-Regular", "Consolas", monospace;
      white-space: pre-wrap;
    }

    .debug-summary {
      margin-top: 14px;
      padding: 16px 18px;
      border-radius: 20px;
      background: rgba(255, 255, 255, 0.8);
      border: 1px solid var(--line);
      color: var(--muted);
      line-height: 1.65;
      box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.82);
    }

    .debug-summary strong {
      color: var(--ink);
    }

    .audio-list {
      display: grid;
      gap: 12px;
      margin-top: 16px;
    }

    .audio-card {
      display: grid;
      gap: 10px;
      padding: 16px;
      border-radius: 20px;
      background: rgba(255, 255, 255, 0.84);
      border: 1px solid var(--line);
      box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.86);
    }

    .audio-card-head {
      display: flex;
      justify-content: space-between;
      align-items: baseline;
      gap: 12px;
      flex-wrap: wrap;
    }

    .audio-card-head strong {
      font-size: 1rem;
    }

    .audio-meta {
      color: var(--muted);
      font-size: 0.92rem;
      line-height: 1.5;
    }

    .audio-card audio {
      width: 100%;
    }

    .artifact-links {
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
      margin-top: 16px;
    }

    .artifact-link {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      padding: 10px 14px;
      border-radius: 999px;
      border: 1px solid var(--line-strong);
      background: rgba(255, 255, 255, 0.92);
      color: var(--ink);
      text-decoration: none;
      font-weight: 700;
      box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.9);
    }

    .warning-list {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      margin-top: 16px;
    }

    .warning-chip {
      display: inline-flex;
      align-items: center;
      padding: 8px 12px;
      border-radius: 999px;
      background: var(--warn-soft);
      color: var(--warn);
      border: 1px solid rgba(179, 92, 0, 0.18);
      font-size: 0.9rem;
      line-height: 1.4;
    }

    .transcript-preview {
      width: 100%;
      min-height: 360px;
      margin-top: 16px;
      padding: 16px;
      border-radius: 22px;
      border: 1px solid var(--line-strong);
      background: linear-gradient(180deg, rgba(255, 255, 255, 0.94), rgba(246, 249, 250, 0.92));
      color: var(--ink-soft);
      font: 14px/1.7 "SFMono-Regular", "Consolas", monospace;
      resize: vertical;
      box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.9);
    }

    .footer-note {
      padding: 16px 18px;
      border-radius: 20px;
      background: rgba(255, 255, 255, 0.68);
      border: 1px solid var(--line);
      box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.84);
    }

    .footer-note p {
      color: var(--muted);
      font-size: 0.95rem;
      line-height: 1.65;
      margin: 8px 0 0;
    }

    @media (max-width: 1040px) {
      .hero {
        grid-template-columns: 1fr;
      }
    }

    @media (max-width: 920px) {
      .grid {
        grid-template-columns: 1fr;
      }

      .meta {
        grid-template-columns: 1fr;
      }

      .panel-head,
      .section-head,
      .form-split,
      .button-row {
        grid-template-columns: 1fr;
        display: grid;
      }

      .section-copy {
        text-align: left;
        max-width: none;
      }

      .shell {
        padding: 20px 14px 36px;
      }

      .hero,
      .card {
        padding: 20px;
      }
    }
  </style>
</head>
<body>
  <div class="shell">
    <section class="hero">
      <div class="hero-copy">
        <div class="eyebrow">Interview Workflow Panel</div>
        <h1>Listen. Record. Transcribe.</h1>
        <p class="subhead">
          This panel keeps the interview flow explicit. It tells you when audio routing should be live,
          when recording is active, and when it is safe to move on to transcription.
        </p>
      </div>

      <aside class="hero-note">
        <div class="section-kicker">Workflow rhythm</div>
        <h3>Keep the capture loop obvious.</h3>
        <ul class="hero-points">
          <li>Route the call to <strong>Interview Output</strong> before recording starts.</li>
          <li>Listen on your aggregate input while the conversation is live.</li>
          <li>Transcribe only after the final chunk has been flushed to disk.</li>
        </ul>
      </aside>
    </section>

    <section class="grid">
      <div class="card status-card">
        <div id="phase-pill" class="phase-pill">Loading</div>
        <h2 id="phase-title">Loading workflow state…</h2>
        <p id="phase-detail" class="lead"></p>

        <div class="next-step">
          <strong id="next-title"></strong>
          <span id="next-detail"></span>
        </div>

        <div class="meta">
          <div class="meta-item">
            <span>Session</span>
            <strong id="session-id">Not started</strong>
          </div>
          <div class="meta-item">
            <span>Device</span>
            <strong id="device-name">Not chosen</strong>
          </div>
          <div class="meta-item">
            <span>Diarization</span>
            <strong id="diarization-status">Checking</strong>
          </div>
        </div>
      </div>

      <div class="card control-card">
        <div class="panel-head">
          <div>
            <div class="section-kicker">Controls</div>
            <h3>Recorder controls</h3>
          </div>
          <div id="refresh-meta" class="status-chip">Auto refresh on</div>
        </div>

        <form id="control-form">
          <label class="field">
            <span class="field-label">Session name</span>
            <input id="session-name" name="session_name" value="interview-session" />
          </label>

          <div class="form-split">
            <label class="field">
              <span class="field-label">Recorder input</span>
              <select id="device-select" name="device"></select>
            </label>

            <label class="field">
              <span class="field-label">Chunk seconds</span>
              <input id="chunk-seconds" name="chunk_seconds" type="number" min="5" step="5" value="60" />
            </label>
          </div>
        </form>

        <div class="action-stack">
          <button id="start-recording" class="primary">Start Listening + Recording</button>

          <div class="button-row">
            <button id="stop-recording" class="danger">Stop Recording</button>
            <button id="start-transcribe" class="secondary">Start Transcription</button>
            <button id="refresh-status" class="secondary">Refresh</button>
          </div>
        </div>

        <div class="footer-note">
          <div class="section-kicker">Routing note</div>
          <p>
            Before recording, route your meeting or system audio to <strong>Interview Output</strong>.
            This recorder should listen on <strong>Aggregate Device</strong> so both microphone and BlackHole audio are captured.
          </p>
        </div>
      </div>
    </section>

    <section class="grid" style="margin-top: 18px;">
      <div class="card">
        <div class="section-head">
          <div>
            <div class="section-kicker">Phase support</div>
            <h3>Live Checklist</h3>
          </div>
          <p class="section-copy">Updates with each workflow phase.</p>
        </div>
        <ul id="checklist" class="checklist"></ul>
      </div>

      <div class="card">
        <div class="section-head">
          <div>
            <div class="section-kicker">Trace</div>
            <h3>Activity Log</h3>
          </div>
          <p class="section-copy">The latest workflow events stay visible here.</p>
        </div>
        <pre id="logs" class="logs">Waiting for activity…</pre>
      </div>
    </section>

    <section class="grid" style="margin-top: 18px;">
      <div class="card">
        <div class="section-head">
          <div>
            <div class="section-kicker">Audio debug</div>
            <h3>Recorded audio inside the UI</h3>
          </div>
          <p class="section-copy">Use these players to confirm the mic and loopback channels are actually present.</p>
        </div>
        <div id="audio-debug-summary" class="debug-summary">No session artifacts yet.</div>
        <div id="audio-player-list" class="audio-list"></div>
        <div id="artifact-links" class="artifact-links"></div>
      </div>

      <div class="card">
        <div class="section-head">
          <div>
            <div class="section-kicker">Transcript debug</div>
            <h3>Live transcript and warnings</h3>
          </div>
          <p class="section-copy">This panel surfaces transcript text, chunk issues, and diarization failures without leaving the browser.</p>
        </div>
        <div id="transcript-meta" class="debug-summary">Transcript output will appear here after transcription starts.</div>
        <div id="warning-list" class="warning-list"></div>
        <textarea id="transcript-preview" class="transcript-preview" readonly placeholder="Transcript text will appear here after transcription."></textarea>
      </div>
    </section>
  </div>

  <script>
    const phasePill = document.getElementById("phase-pill");
    const phaseTitle = document.getElementById("phase-title");
    const phaseDetail = document.getElementById("phase-detail");
    const nextTitle = document.getElementById("next-title");
    const nextDetail = document.getElementById("next-detail");
    const sessionId = document.getElementById("session-id");
    const deviceName = document.getElementById("device-name");
    const diarizationStatus = document.getElementById("diarization-status");
    const deviceSelect = document.getElementById("device-select");
    const sessionNameInput = document.getElementById("session-name");
    const chunkSecondsInput = document.getElementById("chunk-seconds");
    const logs = document.getElementById("logs");
    const checklist = document.getElementById("checklist");
    const startRecordingButton = document.getElementById("start-recording");
    const stopRecordingButton = document.getElementById("stop-recording");
    const startTranscribeButton = document.getElementById("start-transcribe");
    const refreshButton = document.getElementById("refresh-status");
    const refreshMeta = document.getElementById("refresh-meta");
    const audioDebugSummary = document.getElementById("audio-debug-summary");
    const audioPlayerList = document.getElementById("audio-player-list");
    const artifactLinks = document.getElementById("artifact-links");
    const transcriptMeta = document.getElementById("transcript-meta");
    const warningList = document.getElementById("warning-list");
    const transcriptPreview = document.getElementById("transcript-preview");

    let latestStatus = null;
    let sessionNameEdited = false;
    let chunkSecondsEdited = false;

    async function callApi(path, method = "GET", payload = null) {
      const response = await fetch(path, {
        method,
        headers: {"Content-Type": "application/json"},
        body: payload ? JSON.stringify(payload) : null,
      });
      const body = await response.json();
      if (!response.ok) {
        throw new Error(body.error || "Request failed");
      }
      return body;
    }

    function syncDeviceOptions(devices, selected) {
      const current = deviceSelect.value;
      deviceSelect.innerHTML = "";
      for (const device of devices) {
        const option = document.createElement("option");
        option.value = device.name;
        option.textContent = `${device.name} (${device.input_channels} in)`;
        if (device.name === selected || device.name === current) {
          option.selected = true;
        }
        deviceSelect.appendChild(option);
      }
      if (!deviceSelect.value && devices.length > 0) {
        deviceSelect.value = devices[0].name;
      }
    }

    function renderChecklist(items) {
      checklist.innerHTML = "";
      for (const item of items) {
        const li = document.createElement("li");
        const strong = document.createElement("strong");
        strong.textContent = item.title;
        const span = document.createElement("span");
        span.textContent = item.detail;
        li.appendChild(strong);
        li.appendChild(span);
        checklist.appendChild(li);
      }
    }

    function renderAudioDebug(debugSession) {
      if (!debugSession) {
        audioDebugSummary.innerHTML = "<strong>No session selected yet.</strong><br>Start a recording and the captured chunks will appear here.";
        audioPlayerList.innerHTML = "";
        artifactLinks.innerHTML = "";
        transcriptMeta.innerHTML = "<strong>No transcript yet.</strong><br>Once transcription runs, the transcript text and warnings will appear here.";
        transcriptPreview.value = "";
        warningList.innerHTML = "";
        return;
      }

      audioDebugSummary.innerHTML = `<strong>${debugSession.session_id}</strong><br>${debugSession.summary}`;

      audioPlayerList.innerHTML = "";
      for (const item of debugSession.playback_items) {
        const article = document.createElement("article");
        article.className = "audio-card";

        const head = document.createElement("div");
        head.className = "audio-card-head";

        const title = document.createElement("strong");
        title.textContent = item.label;

        const meta = document.createElement("span");
        meta.className = "audio-meta";
        meta.textContent = item.detail;

        head.appendChild(title);
        head.appendChild(meta);

        const audio = document.createElement("audio");
        audio.controls = true;
        audio.preload = "metadata";
        audio.src = item.url;

        article.appendChild(head);
        article.appendChild(audio);
        audioPlayerList.appendChild(article);
      }

      if (!debugSession.playback_items.length) {
        const empty = document.createElement("div");
        empty.className = "debug-summary";
        empty.innerHTML = "<strong>No audio files available yet.</strong><br>Start a recording and wait for the first chunk to flush.";
        audioPlayerList.appendChild(empty);
      }

      artifactLinks.innerHTML = "";
      for (const artifact of debugSession.artifacts) {
        const link = document.createElement("a");
        link.className = "artifact-link";
        link.href = artifact.url;
        link.target = "_blank";
        link.rel = "noreferrer";
        link.textContent = artifact.label;
        artifactLinks.appendChild(link);
      }

      transcriptMeta.innerHTML = `<strong>${debugSession.transcript_title}</strong><br>${debugSession.transcript_summary}`;
      transcriptPreview.value = debugSession.transcript_text || "";

      warningList.innerHTML = "";
      for (const warning of debugSession.warnings) {
        const chip = document.createElement("div");
        chip.className = "warning-chip";
        chip.textContent = warning;
        warningList.appendChild(chip);
      }
    }

    function renderStatus(status) {
      latestStatus = status;
      phasePill.textContent = status.phase_badge;
      phasePill.className = "phase-pill" + (status.phase_level === "warn" ? " warn" : status.phase_level === "error" ? " error" : "");
      phaseTitle.textContent = status.phase_title;
      phaseDetail.textContent = status.phase_detail;
      nextTitle.textContent = status.next_title;
      nextDetail.textContent = status.next_detail;
      sessionId.textContent = status.current_session_id || "Not started";
      deviceName.textContent = status.selected_device || "Not chosen";
      diarizationStatus.textContent = status.has_hf_token ? "Enabled" : "Token missing";
      if (!chunkSecondsEdited) {
        chunkSecondsInput.value = status.chunk_seconds;
      }
      if (!sessionNameEdited && document.activeElement !== sessionNameInput) {
        sessionNameInput.value = status.suggested_session_name;
      }
      syncDeviceOptions(status.devices, status.selected_device);
      renderChecklist(status.checklist);
      logs.textContent = status.logs.length ? status.logs.join("\\n") : "Waiting for activity…";
      renderAudioDebug(status.debug_session);
      refreshMeta.textContent = `Refreshed ${new Date(status.updated_at).toLocaleTimeString([], {hour: "2-digit", minute: "2-digit", second: "2-digit"})}`;
      document.title = `${status.phase_badge} | Interview Flow Panel`;

      startRecordingButton.disabled = !status.can_start_recording;
      stopRecordingButton.disabled = !status.can_stop_recording;
      startTranscribeButton.disabled = !status.can_start_transcription;
    }

    sessionNameInput.addEventListener("input", () => {
      sessionNameEdited = true;
    });

    chunkSecondsInput.addEventListener("input", () => {
      chunkSecondsEdited = true;
    });

    async function refreshStatus() {
      try {
        const status = await callApi("/api/status");
        renderStatus(status);
      } catch (error) {
        phaseTitle.textContent = "UI lost contact with the server";
        phaseDetail.textContent = error.message;
      }
    }

    startRecordingButton.addEventListener("click", async () => {
      try {
        const status = await callApi("/api/record/start", "POST", {
          session_name: sessionNameInput.value,
          device: deviceSelect.value,
          chunk_seconds: Number(chunkSecondsInput.value),
        });
        renderStatus(status);
      } catch (error) {
        alert(error.message);
      }
    });

    stopRecordingButton.addEventListener("click", async () => {
      try {
        const status = await callApi("/api/record/stop", "POST");
        renderStatus(status);
      } catch (error) {
        alert(error.message);
      }
    });

    startTranscribeButton.addEventListener("click", async () => {
      try {
        const status = await callApi("/api/transcribe/start", "POST", {
          session_id: latestStatus?.current_session_id || null,
        });
        renderStatus(status);
      } catch (error) {
        alert(error.message);
      }
    });

    refreshButton.addEventListener("click", refreshStatus);
    refreshStatus();
    setInterval(refreshStatus, 1500);
  </script>
</body>
</html>
"""


def choose_default_device(devices: list[dict[str, Any]], preferred: str | None) -> str | None:
    if preferred:
        lowered = preferred.lower()
        for device in devices:
            if device["name"].lower() == lowered or lowered in device["name"].lower():
                return str(device["name"])
    for device in devices:
        if "aggregate" in device["name"].lower():
            return str(device["name"])
    return str(devices[0]["name"]) if devices else None


def latest_session_id(base_dir: Path) -> str | None:
    if not base_dir.exists():
        return None
    candidates = [path for path in base_dir.iterdir() if path.is_dir() and (path / "session.json").exists()]
    if not candidates:
        return None
    latest = max(candidates, key=lambda path: ((path / "session.json").stat().st_mtime, path.name))
    return latest.name


def file_url_for(session_id: str, relative_path: str) -> str:
    return f"/api/file?session_id={quote(session_id)}&relative_path={quote(relative_path)}"


def build_session_debug_payload(store: SessionStore, session_id: str | None) -> dict[str, Any] | None:
    if not session_id:
        return None
    try:
        session = store.load(session_id)
    except Exception as exc:  # noqa: BLE001
        return {
            "session_id": session_id,
            "summary": f"Could not load session details: {exc}",
            "playback_items": [],
            "artifacts": [],
            "warnings": [str(exc)],
            "transcript_title": "Transcript data unavailable",
            "transcript_summary": "The requested session metadata could not be loaded.",
            "transcript_text": "",
        }

    playback_items: list[dict[str, Any]] = []
    merged_audio = session.transcript_dir / "normalized" / "session_audio.wav"
    if merged_audio.exists():
        merged_relative = str(merged_audio.relative_to(session.root_dir))
        playback_items.append(
            {
                "label": "Merged session audio",
                "detail": "Normalized session-wide playback assembled for transcription.",
                "url": file_url_for(session.session_id, merged_relative),
            }
        )
    for chunk in session.chunks:
        raw_path = session.root_dir / chunk.relative_path
        if raw_path.exists():
            duration = max(chunk.end_seconds - chunk.start_seconds, 0.0)
            playback_items.append(
                {
                    "label": chunk.filename,
                    "detail": f"{duration:.1f}s · {chunk.channels} ch · status={chunk.status}",
                    "url": file_url_for(session.session_id, chunk.relative_path),
                }
            )

    artifact_candidates = [
        ("Session JSON", Path("session.json")),
        ("Transcript TXT", Path("transcript") / "transcript.txt"),
        ("Transcript JSON", Path("transcript") / "transcript.json"),
        ("Segments JSONL", Path("transcript") / "segments.jsonl"),
        ("Transcript SRT", Path("transcript") / "transcript.srt"),
        ("QA Input", Path("analysis") / "qa_input.json"),
    ]
    artifacts = [
        {"label": label, "url": file_url_for(session.session_id, str(relative_path))}
        for label, relative_path in artifact_candidates
        if (session.root_dir / relative_path).exists()
    ]

    transcript_text_path = session.transcript_dir / "transcript.txt"
    transcript_text = transcript_text_path.read_text(encoding="utf-8") if transcript_text_path.exists() else ""

    warnings: list[str] = []
    diarization_error = session.transcription.get("diarization_error")
    if isinstance(diarization_error, str) and diarization_error:
        warnings.append(f"Diarization: {diarization_error}")
    failed_chunks = session.transcription.get("failed_chunks")
    if isinstance(failed_chunks, list):
        for failed in failed_chunks:
            if isinstance(failed, dict):
                chunk_id = failed.get("chunk_id", "chunk")
                error = failed.get("error", "unknown error")
                warnings.append(f"{chunk_id}: {error}")
    warnings.extend(
        f"{chunk.chunk_id}: {chunk.error}"
        for chunk in session.chunks
        if chunk.error and f"{chunk.chunk_id}: {chunk.error}" not in warnings
    )

    transcript_title = "Transcript not generated yet"
    transcript_summary = "Record some audio, then run transcription to populate this panel."
    if transcript_text:
        transcript_title = "Transcript text is available."
        transcript_summary = "You can read and copy the transcript directly from this panel."
    elif session.status in {"transcribing"}:
        transcript_title = "Transcription is in progress."
        transcript_summary = "The transcript preview will populate as soon as the output files are written."
    elif warnings:
        transcript_title = "Transcript or diarization reported warnings."
        transcript_summary = "Review the warnings below and use the artifact links for deeper debugging."

    return {
        "session_id": session.session_id,
        "summary": (
            f"Session {session.session_name} on {session.audio_device} · "
            f"{len(session.chunks)} chunk(s) · {session.channels} input channel(s) · status={session.status}"
        ),
        "playback_items": playback_items,
        "artifacts": artifacts,
        "warnings": warnings,
        "transcript_title": transcript_title,
        "transcript_summary": transcript_summary,
        "transcript_text": transcript_text,
    }


def build_phase_copy(
    *,
    phase: str,
    current_session_id: str | None,
    selected_device: str | None,
    has_hf_token: bool,
    last_error: str | None,
    last_transcription_status: str | None,
) -> dict[str, Any]:
    if phase == "starting":
        return {
            "phase_badge": "Starting",
            "phase_level": "warn",
            "phase_title": "Preparing the recorder.",
            "phase_detail": "The app is opening the selected input device and creating a new session folder.",
            "next_title": "Wait for live recording status.",
            "next_detail": "The panel will switch to Listening and recording are active as soon as capture begins.",
            "checklist": [
                {"title": "Input device", "detail": f"Opening {selected_device or 'the selected device'} for capture."},
                {"title": "Session setup", "detail": "A fresh session directory is being created before the first audio chunk is written."},
            ],
        }
    if phase == "recording":
        return {
            "phase_badge": "Live",
            "phase_level": "ok",
            "phase_title": "Listening and recording are active.",
            "phase_detail": "Leave this panel open, keep your meeting audio routed to Interview Output, and let the interview run.",
            "next_title": "Stop recording right after the interview ends.",
            "next_detail": "Use Stop Recording as soon as the conversation is over so the last chunk is flushed and saved.",
            "checklist": [
                {"title": "Meeting audio routed", "detail": "Your call or system output should be set to Interview Output."},
                {"title": "Recorder is live", "detail": f"The selected input is {selected_device or 'your aggregate device'}."},
                {"title": "After the call", "detail": "Return here and click Start Transcription."},
            ],
        }
    if phase == "stopping":
        return {
            "phase_badge": "Stopping",
            "phase_level": "warn",
            "phase_title": "Stopping safely and flushing the last chunk.",
            "phase_detail": "The recorder is finishing the current buffer so your final audio is not lost.",
            "next_title": "Wait for the panel to switch to transcription-ready.",
            "next_detail": "Once the recorder stops, Start Transcription will become available.",
            "checklist": [
                {"title": "Do not close the tab", "detail": "The recorder still needs a moment to finish cleanly."},
                {"title": "Raw audio is preserved", "detail": "Existing chunks stay on disk even if the final partial chunk is short."},
            ],
        }
    if phase == "transcribing":
        return {
            "phase_badge": "Transcribing",
            "phase_level": "warn",
            "phase_title": "Whisper and transcript assembly are running.",
            "phase_detail": "The app is normalizing audio, building the transcript, and attempting diarization if a token is configured.",
            "next_title": "Wait for transcript completion.",
            "next_detail": "Keep this panel open until the status moves to transcript ready.",
            "checklist": [
                {"title": "Transcription", "detail": "faster-whisper small is processing the saved chunks."},
                {"title": "Speaker diarization", "detail": "Enabled only when HF_TOKEN is configured." if has_hf_token else "HF_TOKEN is missing, so speaker labels will remain UNKNOWN."},
                {"title": "Output location", "detail": "Artifacts are written under sessions/<session_id>/transcript and analysis."},
            ],
        }
    if phase == "completed":
        with_warnings = last_transcription_status == "partial_transcription"
        return {
            "phase_badge": "Ready",
            "phase_level": "warn" if with_warnings else "ok",
            "phase_title": "Transcript is ready." if not with_warnings else "Transcript is ready with warnings.",
            "phase_detail": (
                "Raw audio, transcript text, JSON, SRT, and QA input have been written for this session."
                if not with_warnings
                else "The transcript finished, but diarization or some chunk-level processing reported warnings."
            ),
            "next_title": "Review the transcript artifacts.",
            "next_detail": "You can start another recording now or inspect the generated session outputs.",
            "checklist": [
                {"title": "Transcript files", "detail": "Check transcript.txt, transcript.json, and transcript.srt in the session folder."},
                {"title": "QA input", "detail": "Use analysis/qa_input.json for the next critique and question-answer stage."},
                {"title": "New run", "detail": "You can start another recording immediately if needed."},
            ],
        }
    if phase == "recorded":
        return {
            "phase_badge": "Ready",
            "phase_level": "ok",
            "phase_title": "Recording is complete. Raw audio is safely stored.",
            "phase_detail": "The interview session has been captured. The next step is transcription.",
            "next_title": "Start transcription now.",
            "next_detail": "Use Start Transcription to turn the saved chunks into transcript artifacts.",
            "checklist": [
                {"title": "Raw chunks saved", "detail": f"The current session is {current_session_id or 'saved on disk'}."},
                {"title": "Diarization", "detail": "Configured and ready." if has_hf_token else "Add HF_TOKEN to enable speaker diarization."},
                {"title": "Next action", "detail": "Click Start Transcription when you are ready."},
            ],
        }
    if phase == "error":
        return {
            "phase_badge": "Attention",
            "phase_level": "error",
            "phase_title": "The workflow needs a manual fix.",
            "phase_detail": last_error or "An unexpected error occurred.",
            "next_title": "Fix the issue, then retry.",
            "next_detail": "Use the activity log below to inspect what failed before starting again.",
            "checklist": [
                {"title": "Read the error", "detail": last_error or "Check the log output for more detail."},
                {"title": "Raw audio", "detail": "Any completed chunks were preserved and not deleted."},
            ],
        }
    return {
        "phase_badge": "Ready",
        "phase_level": "ok",
        "phase_title": "Ready to listen and start recording.",
        "phase_detail": "Set your meeting output to Interview Output, keep the recorder on the aggregate device, and start recording just before the interview begins.",
        "next_title": "Turn on listening, then start recording.",
        "next_detail": "Choose the aggregate input below, confirm your session name, and click Start Listening + Recording.",
        "checklist": [
            {"title": "Output routing", "detail": "Send your meeting or system audio to Interview Output so BlackHole receives it."},
            {"title": "Recorder input", "detail": f"Use {selected_device or 'your aggregate device'} as the recorder input."},
            {"title": "Speaker labels", "detail": "Configured." if has_hf_token else "Add HF_TOKEN in .env if you want diarization on the first pass."},
        ],
    }


@dataclass(slots=True)
class EventConsole:
    callback: Any

    def print(self, message: str) -> None:
        self.callback(str(message))


@dataclass(slots=True)
class WorkflowController:
    settings: Settings
    store: SessionStore
    phase: str = "idle"
    current_session_id: str | None = None
    last_error: str | None = None
    last_transcription_status: str | None = None
    logs: list[str] = field(default_factory=list)
    selected_device: str | None = None
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)
    _worker: threading.Thread | None = field(default=None, repr=False)
    _stop_event: threading.Event | None = field(default=None, repr=False)

    def append_log(self, message: str) -> None:
        timestamp = datetime.now().strftime("%H:%M:%S")
        with self._lock:
            self.logs.append(f"[{timestamp}] {message}")
            self.logs = self.logs[-120:]

    def _device_payloads(self) -> list[dict[str, Any]]:
        try:
            return [
                {
                    "index": device.index,
                    "name": device.name,
                    "input_channels": device.max_input_channels,
                    "default_samplerate": device.default_samplerate,
                }
                for device in list_input_devices()
            ]
        except Exception as exc:  # noqa: BLE001
            self.append_log(f"Could not query audio devices: {exc}")
            return []

    def _suggested_session_name(self) -> str:
        now = datetime.now().strftime("interview-%Y%m%d-%H%M")
        return now

    def snapshot(self) -> dict[str, Any]:
        devices = self._device_payloads()
        with self._lock:
            preferred_device = self.selected_device or self.settings.default_device
            selected_device = choose_default_device(devices, preferred_device)
            debug_session_id = self.current_session_id or latest_session_id(self.store.base_dir)
            phase_copy = build_phase_copy(
                phase=self.phase,
                current_session_id=self.current_session_id,
                selected_device=selected_device,
                has_hf_token=bool(self.settings.hf_token),
                last_error=self.last_error,
                last_transcription_status=self.last_transcription_status,
            )
            return {
                **phase_copy,
                "current_session_id": self.current_session_id,
                "selected_device": selected_device,
                "devices": devices,
                "logs": list(self.logs),
                "debug_session": build_session_debug_payload(self.store, debug_session_id),
                "can_start_recording": self.phase in {"idle", "recorded", "completed", "error"},
                "can_stop_recording": self.phase in {"recording", "stopping"},
                "can_start_transcription": self.phase in {"recorded", "completed"},
                "has_hf_token": bool(self.settings.hf_token),
                "suggested_session_name": self._suggested_session_name(),
                "chunk_seconds": self.settings.chunk_seconds,
                "updated_at": to_iso8601(utc_now()),
            }

    def start_recording(self, *, session_name: str, device: str | None, chunk_seconds: int) -> dict[str, Any]:
        with self._lock:
            if self.phase in {"recording", "stopping", "transcribing"}:
                raise RuntimeError("A recording or transcription task is already running.")
            self.phase = "starting"
            self.last_error = None
            self.last_transcription_status = None
            self.selected_device = device or self.settings.default_device
            self._stop_event = threading.Event()

        def worker() -> None:
            console = EventConsole(self.append_log)
            try:
                session = record_session(
                    store=self.store,
                    session_name=session_name,
                    device_query=device or self.settings.default_device,
                    chunk_seconds=chunk_seconds,
                    sample_rate=None,
                    channels=None,
                    console=console,
                    stop_event=self._stop_event,
                    on_session_started=self._on_session_started,
                )
            except Exception as exc:  # noqa: BLE001
                with self._lock:
                    self.phase = "error"
                    self.last_error = str(exc)
                self.append_log(f"Recording failed: {exc}")
                return

            with self._lock:
                self.current_session_id = session.session_id
                self.phase = "recorded"
            self.append_log(f"Recording complete for session {session.session_id}.")

        self._worker = threading.Thread(target=worker, daemon=True)
        self._worker.start()
        return self.snapshot()

    def _on_session_started(self, session) -> None:
        with self._lock:
            self.current_session_id = session.session_id
            self.phase = "recording"
        self.append_log(f"Session started: {session.session_id}")

    def stop_recording(self) -> dict[str, Any]:
        with self._lock:
            if self.phase not in {"recording", "stopping"} or self._stop_event is None:
                raise RuntimeError("Recording is not currently running.")
            self.phase = "stopping"
            self._stop_event.set()
        self.append_log("Stop requested from the UI.")
        return self.snapshot()

    def start_transcription(self, *, session_id: str | None = None) -> dict[str, Any]:
        with self._lock:
            if self.phase == "transcribing":
                raise RuntimeError("Transcription is already running.")
            target_session_id = session_id or self.current_session_id
            if not target_session_id:
                raise RuntimeError("There is no recorded session available to transcribe.")
            self.phase = "transcribing"
            self.last_error = None

        def worker() -> None:
            console = EventConsole(self.append_log)
            try:
                session = process_session_transcription(
                    store=self.store,
                    session_id=target_session_id,
                    settings=self.settings,
                    console=console,
                )
            except Exception as exc:  # noqa: BLE001
                with self._lock:
                    self.phase = "error"
                    self.last_error = str(exc)
                self.append_log(f"Transcription failed: {exc}")
                return

            with self._lock:
                self.current_session_id = session.session_id
                self.last_transcription_status = session.status
                self.phase = "completed"
            self.append_log(f"Transcription complete for session {session.session_id}.")

        self._worker = threading.Thread(target=worker, daemon=True)
        self._worker.start()
        return self.snapshot()


def start_ui_server(
    *,
    settings: Settings,
    store: SessionStore,
    host: str,
    port: int,
) -> None:
    controller = WorkflowController(settings=settings, store=store)

    class UIHandler(BaseHTTPRequestHandler):
        def _file_response(self, path: Path) -> None:
            guessed, _encoding = mimetypes.guess_type(path.name)
            content_type = guessed or "application/octet-stream"
            data = path.read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _json_response(self, payload: dict[str, Any], *, status: HTTPStatus = HTTPStatus.OK) -> None:
            data = json.dumps(payload).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _html_response(self, body: str) -> None:
            data = body.encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _read_json(self) -> dict[str, Any]:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0:
                return {}
            raw = self.rfile.read(length)
            payload = json.loads(raw.decode("utf-8"))
            return payload if isinstance(payload, dict) else {}

        def _handle_error(self, exc: Exception) -> None:
            self._json_response({"error": str(exc)}, status=HTTPStatus.BAD_REQUEST)

        def do_GET(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            path = parsed.path
            if path == "/":
                self._html_response(HTML)
                return
            if path == "/api/status":
                self._json_response(controller.snapshot())
                return
            if path == "/api/file":
                params = parse_qs(parsed.query)
                session_id = params.get("session_id", [None])[0]
                relative_path = params.get("relative_path", [None])[0]
                if not session_id or not relative_path:
                    self.send_error(HTTPStatus.BAD_REQUEST)
                    return
                session = controller.store.load(str(session_id))
                target_path = (session.root_dir / str(relative_path)).resolve()
                session_root = session.root_dir.resolve()
                if session_root != target_path and session_root not in target_path.parents:
                    self.send_error(HTTPStatus.FORBIDDEN)
                    return
                if not target_path.exists() or not target_path.is_file():
                    self.send_error(HTTPStatus.NOT_FOUND)
                    return
                self._file_response(target_path)
                return
            self.send_error(HTTPStatus.NOT_FOUND)

        def do_POST(self) -> None:  # noqa: N802
            path = urlparse(self.path).path
            try:
                payload = self._read_json()
                if path == "/api/record/start":
                    session_name = str(payload.get("session_name") or controller._suggested_session_name())
                    chunk_seconds = int(payload.get("chunk_seconds") or settings.chunk_seconds)
                    device = payload.get("device")
                    if device is not None:
                        device = str(device)
                    self._json_response(
                        controller.start_recording(
                            session_name=session_name,
                            device=device,
                            chunk_seconds=chunk_seconds,
                        )
                    )
                    return
                if path == "/api/record/stop":
                    self._json_response(controller.stop_recording())
                    return
                if path == "/api/transcribe/start":
                    session_id = payload.get("session_id")
                    if session_id is not None:
                        session_id = str(session_id)
                    self._json_response(controller.start_transcription(session_id=session_id))
                    return
                self.send_error(HTTPStatus.NOT_FOUND)
            except Exception as exc:  # noqa: BLE001
                self._handle_error(exc)

        def log_message(self, format: str, *args: Any) -> None:  # noqa: A003
            return

    server = ThreadingHTTPServer((host, port), UIHandler)
    print(f"Interview UI running on http://{host}:{port}")
    print("Open the URL in your browser, then use the panel to start recording and transcription.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down UI server.")
    finally:
        server.server_close()
