import React, { useState } from "react";
import "./CallSummaryPanel.css";

export type LeadPriority = "Urgent" | "Hot" | "Normal";
export type LeadIntent = "Booking" | "Pricing" | "Injury/Medical" | "Complaint" | "General";

export interface CallSummary {
  name: string;
  phone: string;
  language: string;
  duration: string;
  about: string;
  conclusion: string;
  priority?: LeadPriority | "";
  intent?: LeadIntent | string;
  tags: string[];
}

export type SendStatus = "idle" | "sending" | "sent" | "error";

interface CallSummaryPanelProps {
  summary?: Partial<CallSummary>;
  status?: SendStatus;
  live?: boolean;
  onSend?: () => void;
  onEdit?: () => void;
}

export function buildWhatsAppMessage(s: Partial<CallSummary> = {}): string {
  const line = (label: string, v?: string) => (v ? `*${label}:* ${v}` : null);
  const priorityBanner =
    s.priority === "Urgent"
      ? "🚨 *[URGENT LEAD]*"
      : s.priority === "Hot"
      ? "🔥 *[HOT LEAD]*"
      : null;

  return [
    "*New call · FitLife Gym*",
    priorityBanner,
    "",
    line("Caller", s.name),
    line("Phone", s.phone),
    line("Priority", s.priority || undefined),
    line("Intent", s.intent || undefined),
    line("Language", s.language),
    line("Duration", s.duration),
    "",
    line("About", s.about),
    line("Outcome", s.conclusion),
  ]
    .filter((x): x is string => x !== null)
    .join("\n");
}

export default function CallSummaryPanel({
  summary = {},
  status = "idle",
  live = false,
  onSend,
  onEdit,
}: CallSummaryPanelProps) {
  const { name, phone, language, duration, about, conclusion, priority, intent, tags = [] } = summary;
  const [copied, setCopied] = useState(false);
  const hasData = Boolean(name || phone || about || conclusion);

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(buildWhatsAppMessage(summary));
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch {
      /* clipboard blocked */
    }
  };

  const sendLabel = {
    idle: "Send to Owner",
    sending: "Sending…",
    sent: "Sent to owner",
    error: "Retry send",
  }[status];

  const priorityBadgeClass =
    priority === "Urgent"
      ? "bg-red-500/15 text-red-300 border-red-500/45 shadow-[0_0_10px_rgba(239,68,68,0.35)] animate-pulse"
      : priority === "Hot"
      ? "bg-amber-500/15 text-amber-300 border-amber-400/40 shadow-[0_0_8px_rgba(245,158,11,0.25)]"
      : "bg-emerald-500/10 text-emerald-300 border-emerald-400/30";

  const priorityDotClass =
    priority === "Urgent"
      ? "bg-red-400"
      : priority === "Hot"
      ? "bg-amber-400"
      : "bg-emerald-400";

  return (
    <aside className="cs-wrap" aria-label="Call summary">
      <div className="cs-card">
        <header className="cs-head">
          <div className="cs-head-l">
            <div className="cs-icon" aria-hidden="true">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round">
                <rect x="5" y="5" width="14" height="16" rx="2" />
                <rect x="9" y="3" width="6" height="4" rx="1" />
                <path d="M9 14l2 2 4-4" />
              </svg>
            </div>
            <div>
              <div className="cs-title">Call Summary</div>
              <div className="cs-sub">Auto-captured</div>
            </div>
          </div>
          {live && (
            <div className="cs-live">
              <span className="cs-dot" />
              Live
            </div>
          )}
        </header>

        <div className="cs-body">
          {!hasData && <div className="cs-empty">Waiting for caller details…</div>}

          {(priority || intent) && (
            <div className="flex flex-wrap items-center gap-1.5">
              {priority && (
                <span
                  className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[10px] font-semibold uppercase tracking-wider border ${priorityBadgeClass}`}
                >
                  <span className={`w-1.5 h-1.5 rounded-full ${priorityDotClass}`} />
                  {priority}
                </span>
              )}
              {intent && (
                <span className="inline-flex items-center px-2 py-0.5 rounded-full text-[10px] font-medium bg-white/5 text-slate-300 border border-white/15">
                  {intent}
                </span>
              )}
            </div>
          )}

          <div className="cs-box">
            <Row label="NAME" color="#22e5d0" value={name}>
              <circle cx="12" cy="8" r="4" />
              <path d="M4 21a8 8 0 0 1 16 0" />
            </Row>
            <Row label="PHONE" color="#3b9cff" value={phone} mono>
              <path d="M5 4h4l2 5-2.5 1.5a11 11 0 0 0 5 5L15 13l5 2v4a2 2 0 0 1-2 2A16 16 0 0 1 3 6a2 2 0 0 1 2-2z" />
            </Row>
          </div>

          <div className="cs-grid">
            <div className="cs-box cs-mini">
              <div className="cs-label">LANGUAGE</div>
              <div className="cs-val">{language || "—"}</div>
            </div>
            <div className="cs-box cs-mini">
              <div className="cs-label">DURATION</div>
              <div className="cs-val cs-mono">{duration || "—"}</div>
            </div>
          </div>

          <div className="cs-box">
            <div className="cs-label">ABOUT</div>
            <div className="cs-text">{about || "—"}</div>
          </div>

          <div className="cs-box cs-concl">
            <div className="cs-label cs-label-teal">CONCLUSION</div>
            <div className="cs-text cs-text-strong">{conclusion || "—"}</div>
          </div>

          {tags.length > 0 && (
            <div className="cs-tags">
              {tags.slice(0, 3).map((t, i) => (
                <span key={t} className={`cs-tag cs-tag-${i % 3}`}>{t}</span>
              ))}
            </div>
          )}
        </div>

        <footer className="cs-foot">
          <button
            type="button"
            className={`cs-send cs-send-${status}`}
            onClick={onSend}
            disabled={!hasData || status === "sending" || status === "sent"}
          >
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
              <path d="M4 20l1.3-4A8 8 0 1 1 8.2 18.8L4 20z" />
              <path d="M9.5 9.5c.5 2 2 3.5 4 4l1-1.2 1.7.8v1a1.5 1.5 0 0 1-1.5 1.3A7 7 0 0 1 8 10 1.5 1.5 0 0 1 9.3 8.5h1l.8 1.7z" />
            </svg>
            {sendLabel}
          </button>
          {onEdit && (
            <button type="button" className="cs-icon-btn" aria-label="Edit summary" onClick={onEdit}>
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                <path d="M4 20l1-4L16 5l3 3L8 19z" />
                <path d="M14 7l3 3" />
              </svg>
            </button>
          )}
          <button type="button" className="cs-icon-btn" aria-label={copied ? "Copied" : "Copy summary"} onClick={copy}>
            {copied ? (
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#4ade80" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M5 12l4 4 10-10" /></svg>
            ) : (
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                <rect x="9" y="9" width="11" height="11" rx="2" />
                <path d="M5 15V6a2 2 0 0 1 2-2h9" />
              </svg>
            )}
          </button>
        </footer>
      </div>
    </aside>
  );
}

interface RowProps {
  label: string;
  color: string;
  value?: string;
  mono?: boolean;
  children: React.ReactNode;
}

function Row({ label, color, value, mono, children }: RowProps) {
  return (
    <div className="cs-row">
      <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke={color} strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" style={{ flex: "none" }}>
        {children}
      </svg>
      <div>
        <div className="cs-label">{label}</div>
        <div className={`cs-val ${mono ? "cs-mono" : ""}`}>{value || "—"}</div>
      </div>
    </div>
  );
}