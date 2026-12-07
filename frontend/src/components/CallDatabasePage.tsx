import React, { useEffect, useState, useCallback, useMemo } from 'react'
import {
  ArrowLeft,
  Database,
  RefreshCw,
  Search,
  Trash2,
  Copy,
  Check,
  X,
  Calendar,
  Clock,
} from 'lucide-react'
import { buildWhatsAppMessage, CallSummary } from './CallSummaryPanel'
import './CallDatabasePage.css'

export interface SavedCallRecord extends CallSummary {
  id: number
  call_number: number
  session_id: string
  call_date: string
  call_time: string
  created_at: string
  ended_reason?: string
}

interface CallDatabasePageProps {
  onBack: () => void
}

function getApiBase(): string {
  const raw = import.meta.env.VITE_BACKEND_URL || 'localhost:8000'
  if (/^https?:\/\//.test(raw)) return raw.replace(/\/$/, '')
  const proto = raw.includes('localhost') || raw.includes('127.0.0.1') ? 'http' : 'https'
  return `${proto}://${raw.replace(/\/$/, '')}`
}

export default function CallDatabasePage({ onBack }: CallDatabasePageProps) {
  const [calls, setCalls] = useState<SavedCallRecord[]>([])
  const [selectedId, setSelectedId] = useState<number | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [query, setQuery] = useState('')
  const [copied, setCopied] = useState(false)

  const apiBase = useMemo(() => getApiBase(), [])

  const fetchCalls = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const res = await fetch(`${apiBase}/api/calls`)
      if (!res.ok) throw new Error(`Server returned ${res.status}`)
      const data = await res.json()
      const items: SavedCallRecord[] = Array.isArray(data.calls) ? data.calls : []
      setCalls(items)
    } catch (err: any) {
      setError(err.message || 'Could not load call records')
    } finally {
      setLoading(false)
    }
  }, [apiBase])

  useEffect(() => {
    fetchCalls()
  }, [fetchCalls])

  const filteredCalls = useMemo(() => {
    const q = query.trim().toLowerCase()
    if (!q) return calls
    return calls.filter(c =>
      [
        `#${c.call_number}`,
        c.call_date,
        c.call_time,
        c.name,
        c.phone,
        c.language,
        c.about,
        c.conclusion,
        c.priority,
        c.intent,
        ...(c.tags || []),
      ]
        .join(' ')
        .toLowerCase()
        .includes(q)
    )
  }, [calls, query])

  const selectedCall = useMemo(
    () => calls.find(c => c.id === selectedId) || null,
    [calls, selectedId]
  )

  const handleCopy = async (call: SavedCallRecord) => {
    try {
      const text = `*Call #${call.call_number} · ${call.call_date} ${call.call_time}*\n` + buildWhatsAppMessage(call)
      await navigator.clipboard.writeText(text)
      setCopied(true)
      setTimeout(() => setCopied(false), 1600)
    } catch {
      /* clipboard blocked */
    }
  }

  const handleDelete = async (callId: number) => {
    try {
      const res = await fetch(`${apiBase}/api/calls/${callId}`, { method: 'DELETE' })
      if (!res.ok) return
      setCalls(prev => prev.filter(c => c.id !== callId))
      if (selectedId === callId) setSelectedId(null)
    } catch {
      /* ignore */
    }
  }

  const priorityBadgeClass = (priority?: string) =>
    priority === 'Urgent'
      ? 'bg-red-500/15 text-red-300 border-red-500/45 shadow-[0_0_10px_rgba(239,68,68,0.35)] animate-pulse'
      : priority === 'Hot'
      ? 'bg-amber-500/15 text-amber-300 border-amber-400/40 shadow-[0_0_8px_rgba(245,158,11,0.25)]'
      : 'bg-emerald-500/10 text-emerald-300 border-emerald-400/30'

  const priorityDotClass = (priority?: string) =>
    priority === 'Urgent'
      ? 'db-dot-urgent'
      : priority === 'Hot'
      ? 'db-dot-hot'
      : 'db-dot-normal'

  return (
    <div className="db-page">
      {/* ── Header ── */}
      <header className="db-header">
        <div className="flex items-center gap-4">
          <button type="button" onClick={onBack} className="db-back-btn">
            <ArrowLeft size={14} />
            <span>Back</span>
          </button>

          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-[10px] bg-[#0B0F14] border border-[#3EB489]/50 flex items-center justify-center text-[#A7F3D0] shadow-[0_0_14px_rgba(62,180,137,0.35)]">
              <Database size={17} />
            </div>
            <div>
              <h1 className="water-title">JAAGRUTHSAI REDDY J P - CALL DATABASE</h1>
              <p className="text-[11px] text-[#A7F3D0]/60 font-medium tracking-widest uppercase">
                Saved Call Capsules
              </p>
            </div>
          </div>
        </div>

        <div className="flex items-center gap-2.5">
          <span className="db-stat-pill">
            <span className="w-1.5 h-1.5 rounded-full bg-[#22e5d0] animate-pulse" />
            {calls.length} {calls.length === 1 ? 'Call' : 'Calls'} Saved
          </span>
          <button type="button" onClick={fetchCalls} className="db-refresh-btn" title="Refresh records">
            <RefreshCw size={13} className={loading ? 'animate-spin' : ''} />
            <span>Refresh</span>
          </button>
        </div>
      </header>

      <main className="db-main">
        {/* ── Search Bar ── */}
        <div className="db-toolbar">
          <div className="db-search-wrap">
            <Search size={14} className="db-search-icon" />
            <input
              type="text"
              value={query}
              onChange={e => setQuery(e.target.value)}
              placeholder="Search by call #, date, name, phone, or service..."
              className="db-search"
            />
          </div>
          <p className="text-xs text-slate-400">
            Click any capsule to glow &amp; view complete call summary
          </p>
        </div>

        {error && (
          <div className="bg-red-500/10 border border-red-500/25 rounded-xl px-4 py-3 text-sm text-red-200 flex items-center justify-between">
            <span>{error}</span>
            <button onClick={fetchCalls} className="text-xs underline text-red-300">Retry</button>
          </div>
        )}

        {/* ── Empty / Loading / Capsules + Expanded Detail ── */}
        {loading && calls.length === 0 ? (
          <div className="db-empty-state">Loading saved calls...</div>
        ) : filteredCalls.length === 0 ? (
          <div className="db-empty-state">
            <Database size={30} className="mx-auto mb-3 text-slate-600" />
            <p className="text-sm font-medium text-slate-300">
              {calls.length === 0
                ? 'No calls saved yet. Complete a call and it will appear here as Capsule #1.'
                : 'No calls match your search.'}
            </p>
          </div>
        ) : (
          <div className="db-workspace">
            {/* ── Small Capsules Grid (Preview: Call #, Date, Time) ── */}
            <div className="db-capsules-grid">
              {filteredCalls.map(call => {
                const isActive = call.id === selectedId
                return (
                  <button
                    key={call.id}
                    type="button"
                    onClick={() => setSelectedId(prev => (prev === call.id ? null : call.id))}
                    className={`db-capsule ${isActive ? 'is-active' : ''}`}
                    aria-pressed={isActive}
                  >
                    <span className="db-capsule-num">#{call.call_number}</span>
                    <span className="db-capsule-meta">
                      <span className="db-capsule-date">{call.call_date}</span>
                      <span className="db-capsule-time">{call.call_time}</span>
                    </span>
                    <span
                      className={`db-capsule-dot ${priorityDotClass(call.priority)}`}
                      title={call.priority || 'Normal'}
                    />
                  </button>
                )
              })}
            </div>

            {/* ── Full Call Summary Showcase (Opens when a capsule is clicked) ── */}
            {selectedCall && (
              <aside className="db-detail-col" aria-label="Selected call full details">
                <div className="db-detail-frame">
                  <div className="db-detail-card">
                    <header className="cs-head">
                      <div className="cs-head-l">
                        <div className="cs-icon" aria-hidden="true">
                          <span className="text-[11px] font-bold font-mono">#{selectedCall.call_number}</span>
                        </div>
                        <div>
                          <div className="cs-title">Call #{selectedCall.call_number} Summary</div>
                          <div className="cs-sub flex items-center gap-2">
                            <span className="inline-flex items-center gap-1">
                              <Calendar size={10} /> {selectedCall.call_date}
                            </span>
                            <span className="inline-flex items-center gap-1">
                              <Clock size={10} /> {selectedCall.call_time}
                            </span>
                          </div>
                        </div>
                      </div>
                      <button
                        type="button"
                        onClick={() => setSelectedId(null)}
                        className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-white/10 transition-colors"
                        title="Close details"
                      >
                        <X size={15} />
                      </button>
                    </header>

                    <div className="cs-body">
                      {(selectedCall.priority || selectedCall.intent) && (
                        <div className="flex flex-wrap items-center gap-1.5">
                          {selectedCall.priority && (
                            <span
                              className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[10px] font-semibold uppercase tracking-wider border ${priorityBadgeClass(selectedCall.priority)}`}
                            >
                              {selectedCall.priority}
                            </span>
                          )}
                          {selectedCall.intent && (
                            <span className="inline-flex items-center px-2 py-0.5 rounded-full text-[10px] font-medium bg-white/5 text-slate-300 border border-white/15">
                              {selectedCall.intent}
                            </span>
                          )}
                          {selectedCall.ended_reason === 'inactivity' && (
                            <span className="inline-flex items-center px-2 py-0.5 rounded-full text-[10px] font-medium bg-amber-500/10 text-amber-300 border border-amber-400/30">
                              15s Timeout
                            </span>
                          )}
                        </div>
                      )}

                      <div className="cs-box">
                        <div className="cs-row">
                          <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="#22e5d0" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" style={{ flex: 'none' }}>
                            <circle cx="12" cy="8" r="4" />
                            <path d="M4 21a8 8 0 0 1 16 0" />
                          </svg>
                          <div>
                            <div className="cs-label">NAME</div>
                            <div className="cs-val">{selectedCall.name || '—'}</div>
                          </div>
                        </div>
                        <div className="cs-row">
                          <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="#3b9cff" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" style={{ flex: 'none' }}>
                            <path d="M5 4h4l2 5-2.5 1.5a11 11 0 0 0 5 5L15 13l5 2v4a2 2 0 0 1-2 2A16 16 0 0 1 3 6a2 2 0 0 1 2-2z" />
                          </svg>
                          <div>
                            <div className="cs-label">PHONE</div>
                            <div className="cs-val cs-mono">{selectedCall.phone || '—'}</div>
                          </div>
                        </div>
                      </div>

                      <div className="cs-grid">
                        <div className="cs-box cs-mini">
                          <div className="cs-label">LANGUAGE</div>
                          <div className="cs-val">{selectedCall.language || '—'}</div>
                        </div>
                        <div className="cs-box cs-mini">
                          <div className="cs-label">DURATION</div>
                          <div className="cs-val cs-mono">{selectedCall.duration || '—'}</div>
                        </div>
                      </div>

                      <div className="cs-box">
                        <div className="cs-label">ABOUT</div>
                        <div className="cs-text">{selectedCall.about || '—'}</div>
                      </div>

                      <div className="cs-box cs-concl">
                        <div className="cs-label cs-label-teal">CONCLUSION</div>
                        <div className="cs-text cs-text-strong">{selectedCall.conclusion || '—'}</div>
                      </div>

                      {selectedCall.tags && selectedCall.tags.length > 0 && (
                        <div className="cs-tags">
                          {selectedCall.tags.slice(0, 3).map((t, i) => (
                            <span key={t} className={`cs-tag cs-tag-${i % 3}`}>{t}</span>
                          ))}
                        </div>
                      )}
                    </div>

                    <footer className="cs-foot">
                      <button
                        type="button"
                        onClick={() => handleCopy(selectedCall)}
                        className="cs-send"
                      >
                        {copied ? <Check size={15} /> : <Copy size={15} />}
                        {copied ? 'Copied Summary!' : 'Copy Full Info'}
                      </button>
                      <button
                        type="button"
                        onClick={() => handleDelete(selectedCall.id)}
                        className="cs-icon-btn hover:text-red-400 hover:border-red-500/40"
                        title="Delete record"
                        aria-label="Delete record"
                      >
                        <Trash2 size={15} />
                      </button>
                    </footer>
                  </div>
                </div>
              </aside>
            )}
          </div>
        )}
      </main>
    </div>
  )
}