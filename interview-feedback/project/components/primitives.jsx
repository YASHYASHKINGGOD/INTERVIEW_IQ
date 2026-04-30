// Shared primitive components for InterviewIQ

const { useState, useEffect, useRef, useMemo } = React;

// ---------- Score Dial ----------
function ScoreDial({ score, label, size = 54, strokeWidth = 3 }) {
  const r = size / 2 - strokeWidth;
  const c = 2 * Math.PI * r;
  const dash = c * (score / 100);
  const colorClass = labelColorClass(label);
  const colors = {
    "dial-strong": "var(--strong)",
    "dial-good": "var(--accent)",
    "dial-needs": "var(--needs)",
    "dial-weak": "var(--weak)",
  };
  const stroke = colors[colorClass];
  const numSize = size < 70 ? 20 : size * 0.4;
  return (
    <div className={`dial ${colorClass}`} style={{ width: size, height: size }}>
      <svg width={size} height={size}>
        <circle cx={size/2} cy={size/2} r={r} fill="none" stroke="var(--line)" strokeWidth={strokeWidth} />
        <circle
          cx={size/2} cy={size/2} r={r}
          fill="none"
          stroke={stroke}
          strokeWidth={strokeWidth}
          strokeDasharray={`${dash} ${c}`}
          strokeLinecap="round"
        />
      </svg>
      <span className="dial-num" style={{ fontSize: numSize }}>{score}</span>
    </div>
  );
}

// ---------- Badge ----------
function Badge({ label, children, variant }) {
  const cls = variant ? `badge badge-${variant}` : `badge ${labelBadgeClass(label)}`;
  return <span className={cls}>{children}</span>;
}

// ---------- TopBar ----------
function TopBar({ route, setRoute, recording, recSeconds, onStopRecording }) {
  return (
    <div className="topbar">
      <div className="logo"><span className="ast">✳</span>InterviewIQ</div>
      <nav className="nav">
        {[
          ["home", "Home"],
          ["history", "History"],
          ["progress", "Progress"],
        ].map(([k, lbl]) => (
          <button key={k} className={route.name === k ? "active" : ""} onClick={() => setRoute({ name: k })}>
            {lbl}
          </button>
        ))}
      </nav>
      <div className="top-right">
        <span className="kbd">⌘ K</span>
        <div className="avatar">{DATA.user.initials}</div>
      </div>
    </div>
  );
}

// ---------- Signal Bars ----------
function SignalBars({ signals }) {
  const labels = {
    clarity: "Clarity",
    structure: "Structure",
    specificity: "Specificity",
    confidence: "Confidence",
    conciseness: "Conciseness",
  };
  return (
    <div>
      {Object.entries(signals).map(([k, v]) => {
        const color =
          v >= 70 ? "var(--strong)" :
          v >= 55 ? "var(--accent)" :
          v >= 40 ? "var(--needs)" : "var(--weak)";
        return (
          <div className="signal-row" key={k}>
            <span className="signal-label">{labels[k]}</span>
            <div className="signal-track"><div className="signal-fill" style={{ width: v + "%", background: color }} /></div>
            <span className="signal-val">{v}</span>
          </div>
        );
      })}
    </div>
  );
}

// ---------- Rec Dock ----------
function RecDock({ seconds, onStop, onPause, paused }) {
  const m = Math.floor(seconds / 60);
  const s = seconds % 60;
  return (
    <div className="rec-dock">
      <span className="rec-dot" />
      <span style={{ fontSize: 13 }}>{paused ? "Paused" : "Recording"}</span>
      <span className="timer">{String(m).padStart(2,"0")}:{String(s).padStart(2,"0")}</span>
      <span style={{ opacity: 0.4 }}>·</span>
      <span style={{ fontSize: 12, opacity: 0.75 }}>interviewer + mic</span>
      <button onClick={onPause}>{paused ? "Resume" : "Pause"}</button>
      <button className="stop" onClick={onStop}>Stop</button>
    </div>
  );
}

Object.assign(window, { ScoreDial, Badge, TopBar, SignalBars, RecDock });
