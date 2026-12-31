import React, { useEffect, useState, useCallback, useMemo } from 'react'
import {
  ArrowLeft,
  Database,
  RefreshCw,
  Search,
  Copy,
  Check,
  X,
  Calendar,
  Clock,
  Download,
  Send,
  BarChart3,
  Flame,
  TrendingUp,
  PhoneCall,
  IndianRupee,
  MessageSquare,
  Eye,
} from 'lucide-react'
import { buildWhatsAppMessage, CallSummary } from './CallSummaryPanel'
import { authFetch, UserProfile } from '../lib_temp/api'
import './CallDatabasePage.css'

export interface TranscriptTurn {
  role: string
  content: string
}

export interface SavedCallRecord extends CallSummary {
  id: string
  call_number: number
  session_id: string
  started_at: string
  ended_at: string
  call_date: string
  call_time: string
  duration_seconds: number
  transcript: TranscriptTurn[]
  is_lead: boolean
  email?: string
  ended_reason?: string
}

interface RoiMetrics {
  total_calls: number
  total_seconds: number
  total_minutes: number
  leads: number
  cost_per_minute: number
  value_per_lead: number
  cost_of_calls: number
  estimated_revenue: number
}

interface CallDatabasePageProps {
  onBack: () => void
  targetUserId?: string
  readOnly?: boolean
}

type PriorityFilter = 'All' | 'Urgent' | 'Hot' | 'Normal'

function formatTotalDuration(totalSeconds: number): string {
  if (totalSeconds <= 0) return '0m 0s'
  const mins = Math.floor(totalSeconds / 60)
  const secs = totalSeconds % 60
  return `${mins}m ${secs}s`
}

function formatIsoTime(iso?: string): string {
  if (!iso) return '—'
  try {
    return new Date(iso).toLocaleTimeString('en-IN', {
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
    })
  } catch {
    return '—'
  }
}

function normalizePriority(priority?: string): 'Urgent' | 'Hot' | 'Normal' {
  if (priority === 'Urgent') return 'Urgent'
  if (priority === 'Hot') return 'Hot'
  return 'Normal'
}

function csvCell(value: unknown): string {
  const str = String(value ?? '').replace(/\r?\n/g, ' ').replace(/"/g, '""')
  return `"${str}"`
}

const EMPTY_ROI: RoiMetrics = {
  total_calls: 0,
  total_seconds: 0,
  total_minutes: 0,
  leads: 0,
  cost_per_minute: 1.6,
  value_per_lead: 500,
  cost_of_calls: 0,
  estimated_revenue: 0,
}

export default function CallDatabasePage({
  onBack,
  targetUserId,
  readOnly = false,
}: CallDatabasePageProps) {
  const [viewerProfile, setViewerProfile] = useState<UserProfile | null>(null)
  const [calls, setCalls] = useState<SavedCallRecord[]>([])
  const [roi, setRoi] = useState<RoiMetrics>(EMPTY_ROI)
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [query, setQuery] = useState('')
  const [priorityFilter, setPriorityFilter] = useState<PriorityFilter>('All')
  const [languageFilter, setLanguageFilter] = useState<string>('All')
  const [showAnalytics, setShowAnalytics] = useState(true)
  const [copied, setCopied] = useState(false)
  const [exported, setExported] = useState(false)

  const fetchCalls = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const endpoint = targetUserId
        ? `/api/owner/users/${encodeURIComponent(targetUserId)}/dashboard`
        : '/api/calls'
      const res = await authFetch(endpoint)
      if (!res.ok) {
        const body = await res.json().catch(() => ({}))
        throw new Error(body.detail || `Server returned ${res.status}`)
      }
      const data = await res.json()
      setViewerProfile(data.profile || null)
      setCalls(Array.isArray(data.calls) ? data.calls : [])
      setRoi(data.roi || EMPTY_ROI)
    } catch (err: any) {
      setError(err.message || 'Could not load call records')
    } finally {
      setLoading(false)
    }
  }, [targetUserId])

  useEffect(() => {
    fetchCalls()
  }, [fetchCalls])

  const priorityCounts = useMemo(() => {
    const counts = { All: calls.length, Urgent: 0, Hot: 0, Normal: 0 }
    for (const c of calls) {
      counts[normalizePriority(c.priority)] += 1
    }
    return counts
  }, [calls])

  const availableLanguages = useMemo(() => {
    const set = new Set<string>()
    for (const c of calls) {
      const lang = c.language?.trim()
      if (lang && lang !== '—') set.add(lang)
    }
    return Array.from(set).sort()
  }, [calls])

  const filteredCalls = useMemo(() => {
    const q = query.trim().toLowerCase()
    return calls.filter(c => {
      if (priorityFilter !== 'All' && normalizePriority(c.priority) !== priorityFilter) {
        return false
      }
      if (languageFilter !== 'All' && (c.language?.trim() || '') !== languageFilter) {
        return false
      }
      if (!q) return true
      const transcriptText = (c.transcript || []).map(t => t.content).join(' ')
      return [
        `#${c.call_number}`,
        c.call_date,
        c.call_time,
        c.name,
        c.phone,
        c.email,
        c.language,
        c.about,
        c.conclusion,
        c.priority,
        c.intent,
        c.is_lead ? 'lead' : '',
        ...(c.tags || []),
        transcriptText,
      ]
        .join(' ')
        .toLowerCase()
        .includes(q)
    })
  }, [calls, query, priorityFilter, languageFilter])

  const selectedCall = useMemo(
    () => calls.find(c => c.id === selectedId) || null,
    [calls, selectedId]
  )

  const handleCopy = async (call: SavedCallRecord) => {
    try {
      const text =
        `*Call #${call.call_number} · ${call.call_date} ${call.call_time}*\n` +
        buildWhatsAppMessage(call)
      await navigator.clipboard.writeText(text)
      setCopied(true)
      setTimeout(() => setCopied(false), 1600)
    } catch {
      /* clipboard blocked */
    }
  }

  const handleSendWhatsApp = (call: SavedCallRecord) => {
    const text =
      `*Call #${call.call_number} · ${call.call_date} ${call.call_time}*\n` +
      buildWhatsAppMessage(call)
    const url = `https://wa.me/?text=${encodeURIComponent(text)}`
    window.open(url, '_blank', 'noopener,noreferrer')
  }

  const handleExportCsv = () => {
    const rows = filteredCalls.length > 0 ? filteredCalls : calls
    if (rows.length === 0) return

    const headers = [
      'Call #',
      'Date',
      'Start Time',
      'End Time',
      'Duration',
      'Lead',
      'Name',
      'Phone',
      'Email',
      'Priority',
      'Intent',
      'Language',
      'About',
      'Conclusion',
      'Transcript',
    ]

    const lines = [
      headers.map(csvCell).join(','),
      ...rows.map(c =>
        [
          `#${c.call_number}`,
          c.call_date,
          formatIsoTime(c.started_at),
          formatIsoTime(c.ended_at),
          c.duration || '',
          c.is_lead ? 'Yes' : 'No',
          c.name || '',
          c.phone || '',
          c.email || '',
          normalizePriority(c.priority),
          c.intent || '',
          c.language || '',
          c.about || '',
          c.conclusion || '',
          (c.transcript || [])
            .map(t => `${t.role === 'user' ? 'Caller' : 'Priya'}: ${t.content}`)
            .join(' | '),
        ]
          .map(csvCell)
          .join(',')
      ),
    ]

    const blob = new Blob([lines.join('\n')], { type: 'text/csv;charset=utf-8;' })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    const stamp = new Date().toISOString().slice(0, 10)
    link.href = url
    link.download = `priya-calls-${stamp}.csv`
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
    URL.revokeObjectURL(url)

    setExported(true)
    setTimeout(() => setExported(false), 1800)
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

  const headingLabel = viewerProfile?.business_name || viewerProfile?.full_name || 'YOUR'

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
              <h1 className="water-title">{headingLabel.toUpperCase()} - CALL DATABASE</h1>
              <p className="text-[11px] text-[#A7F3D0]/60 font-medium tracking-widest uppercase">
                {viewerProfile
                  ? `${viewerProfile.full_name} · ${viewerProfile.email}`
                  : 'Call History, Transcripts & ROI'}
              </p>
            </div>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {readOnly && (
            <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-[11px] font-semibold bg-amber-500/15 text-amber-300 border border-amber-400/40">
              <Eye size={13} />
              Read-Only View
            </span>
          )}
          <span className="db-stat-pill">
            <span className="w-1.5 h-1.5 rounded-full bg-[#22e5d0] animate-pulse" />
            {calls.length} {calls.length === 1 ? 'Call' : 'Calls'}
          </span>
          <button
            type="button"
            onClick={() => setShowAnalytics(prev => !prev)}
            className="db-refresh-btn"
          >
            <BarChart3 size={13} />
            <span>{showAnalytics ? 'Hide ROI' : 'Show ROI'}</span>
          </button>
          <button
            type="button"
            onClick={handleExportCsv}
            disabled={calls.length === 0}
            className="db-refresh-btn disabled:opacity-40 disabled:cursor-not-allowed"
          >
            {exported ? <Check size={13} className="text-emerald-300" /> : <Download size={13} />}
            <span>{exported ? 'Exported!' : 'Export CSV'}</span>
          </button>
          <button type="button" onClick={fetchCalls} className="db-refresh-btn">
            <RefreshCw size={13} className={loading ? 'animate-spin' : ''} />
            <span>Refresh</span>
          </button>
        </div>
      </header>

      <main className="db-main">
        {/* ── Per-User ROI Analytics Panel (₹) ── */}
        {showAnalytics && (
          <section
            aria-label="ROI Analytics"
            className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3 mb-4"
          >
            <div className="rounded-xl bg-[#0B0F14]/90 border border-cyan-400/25 px-4 py-3">
              <div className="flex items-center justify-between text-[10px] font-semibold uppercase tracking-wider text-cyan-300/80">
                <span>Total Calls</span>
                <PhoneCall size={13} />
              </div>
              <div className="mt-1.5 flex items-baseline gap-2">
                <span className="text-xl font-bold text-white font-mono">{roi.total_calls}</span>
                <span className="text-[11px] text-slate-400">conversations</span>
              </div>
            </div>

            <div className="rounded-xl bg-[#0B0F14]/90 border border-blue-400/25 px-4 py-3">
              <div className="flex items-center justify-between text-[10px] font-semibold uppercase tracking-wider text-blue-300/80">
                <span>Total Minutes</span>
                <Clock size={13} />
              </div>
              <div className="mt-1.5 flex items-baseline gap-2">
                <span className="text-xl font-bold text-white font-mono">
                  {roi.total_minutes.toFixed(2)}m
                </span>
                <span className="text-[11px] text-slate-400">
                  ({formatTotalDuration(roi.total_seconds)})
                </span>
              </div>
            </div>

            <div className="rounded-xl bg-[#0B0F14]/90 border border-amber-400/25 px-4 py-3">
              <div className="flex items-center justify-between text-[10px] font-semibold uppercase tracking-wider text-amber-300/80">
                <span>Leads Captured</span>
                <Flame size={13} />
              </div>
              <div className="mt-1.5 flex items-baseline gap-2">
                <span className="text-xl font-bold text-amber-300 font-mono">{roi.leads}</span>
                <span className="text-[11px] text-slate-400">max 1 per call</span>
              </div>
            </div>

            <div className="rounded-xl bg-[#0B0F14]/90 border border-emerald-400/30 px-4 py-3">
              <div className="flex items-center justify-between text-[10px] font-semibold uppercase tracking-wider text-emerald-300/85">
                <span>Cost of Calls</span>
                <IndianRupee size={13} />
              </div>
              <div className="mt-1.5 flex items-baseline gap-2">
                <span className="text-xl font-bold text-emerald-300 font-mono">
                  ₹{roi.cost_of_calls.toFixed(2)}
                </span>
                <span className="text-[11px] text-slate-400">
                  ₹{roi.cost_per_minute.toFixed(2)}/min
                </span>
              </div>
            </div>

            <div className="rounded-xl bg-[#0B0F14]/90 border border-[#22e5d0]/35 px-4 py-3">
              <div className="flex items-center justify-between text-[10px] font-semibold uppercase tracking-wider text-[#22e5d0]">
                <span>Est. Revenue Gained</span>
                <TrendingUp size={13} />
              </div>
              <div className="mt-1.5 flex items-baseline gap-2">
                <span className="text-xl font-bold text-[#22e5d0] font-mono">
                  ₹{roi.estimated_revenue.toFixed(2)}
                </span>
                <span className="text-[11px] text-slate-400">
                  ₹{roi.value_per_lead.toFixed(0)}/lead
                </span>
              </div>
            </div>
          </section>
        )}

        {/* ── Search Bar & Filters ── */}
        <div className="db-toolbar flex-wrap gap-3">
          <div className="db-search-wrap">
            <Search size={14} className="db-search-icon" />
            <input
              type="text"
              value={query}
              onChange={e => setQuery(e.target.value)}
              placeholder="Search by call #, date, name, phone, or transcript..."
              className="db-search"
            />
          </div>

          <div className="flex flex-wrap items-center gap-1.5">
            {(['All', 'Urgent', 'Hot', 'Normal'] as PriorityFilter[]).map(level => {
              const active = priorityFilter === level
              const activeStyle =
                level === 'Urgent'
                  ? 'bg-red-500/20 text-red-200 border-red-400/50'
                  : level === 'Hot'
                  ? 'bg-amber-500/20 text-amber-200 border-amber-400/50'
                  : level === 'Normal'
                  ? 'bg-emerald-500/20 text-emerald-200 border-emerald-400/50'
                  : 'bg-[#22e5d0]/20 text-[#A7F3D0] border-[#22e5d0]/50'
              return (
                <button
                  key={level}
                  type="button"
                  onClick={() => setPriorityFilter(level)}
                  className={`px-2.5 py-1 rounded-full text-[11px] font-medium border transition-colors ${
                    active
                      ? activeStyle
                      : 'bg-white/5 text-slate-400 border-white/10 hover:text-white hover:border-white/25'
                  }`}
                >
                  {level} <span className="opacity-70 font-mono">({priorityCounts[level]})</span>
                </button>
              )
            })}

            {availableLanguages.length > 1 && (
              <select
                value={languageFilter}
                onChange={e => setLanguageFilter(e.target.value)}
                aria-label="Filter calls by language"
                className="px-2.5 py-1 rounded-full text-[11px] font-medium bg-[#0B0F14] text-slate-200 border border-white/15 focus:outline-none focus:border-[#22e5d0]/50"
              >
                <option value="All">All Languages</option>
                {availableLanguages.map(lang => (
                  <option key={lang} value={lang}>
                    {lang}
                  </option>
                ))}
              </select>
            )}
          </div>
        </div>

        {error && (
          <div className="bg-red-500/10 border border-red-500/25 rounded-xl px-4 py-3 text-sm text-red-200 flex items-center justify-between">
            <span>{error}</span>
            <button onClick={fetchCalls} className="text-xs underline text-red-300">
              Retry
            </button>
          </div>
        )}

        {/* ── Calls List + Full Summary & Transcript Panel ── */}
        {loading && calls.length === 0 ? (
          <div className="db-empty-state">Loading saved calls...</div>
        ) : filteredCalls.length === 0 ? (
          <div className="db-empty-state">
            <Database size={30} className="mx-auto mb-3 text-slate-600" />
            <p className="text-sm font-medium text-slate-300">
              {calls.length === 0
                ? 'No calls saved yet. Talk to Priya and completed calls will appear here.'
                : 'No calls match your current search or filter.'}
            </p>
          </div>
        ) : (
          <div className="db-workspace">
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
                      <span className="db-capsule-date">
                        {call.call_date} {call.is_lead ? '· LEAD' : ''}
                      </span>
                      <span className="db-capsule-time">
                        {call.call_time} · {call.duration}
                      </span>
                    </span>
                    <span
                      className={`db-capsule-dot ${priorityDotClass(call.priority)}`}
                      title={call.priority || 'Normal'}
                    />
                  </button>
                )
              })}
            </div>

            {selectedCall && (
              <aside className="db-detail-col" aria-label="Selected call full details">
                <div className="db-detail-frame">
                  <div className="db-detail-card">
                    <header className="cs-head">
                      <div className="cs-head-l">
                        <div className="cs-icon" aria-hidden="true">
                          <span className="text-[11px] font-bold font-mono">
                            #{selectedCall.call_number}
                          </span>
                        </div>
                        <div>
                          <div className="cs-title">Call #{selectedCall.call_number}</div>
                          <div className="cs-sub flex flex-wrap items-center gap-2">
                            <span className="inline-flex items-center gap-1">
                              <Calendar size={10} /> {selectedCall.call_date}
                            </span>
                            <span className="inline-flex items-center gap-1">
                              <Clock size={10} /> {formatIsoTime(selectedCall.started_at)} →{' '}
                              {formatIsoTime(selectedCall.ended_at)}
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
                      <div className="flex flex-wrap items-center gap-1.5">
                        {selectedCall.is_lead && (
                          <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-[10px] font-semibold uppercase tracking-wider bg-[#22e5d0]/20 text-[#A7F3D0] border border-[#22e5d0]/50">
                            Lead
                          </span>
                        )}
                        {selectedCall.priority && (
                          <span
                            className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[10px] font-semibold uppercase tracking-wider border ${priorityBadgeClass(
                              selectedCall.priority
                            )}`}
                          >
                            {selectedCall.priority}
                          </span>
                        )}
                        {selectedCall.intent && (
                          <span className="inline-flex items-center px-2 py-0.5 rounded-full text-[10px] font-medium bg-white/5 text-slate-300 border border-white/15">
                            {selectedCall.intent}
                          </span>
                        )}
                      </div>

                      <div className="cs-box">
                        <div className="cs-row">
                          <div>
                            <div className="cs-label">NAME</div>
                            <div className="cs-val">{selectedCall.name || '—'}</div>
                          </div>
                        </div>
                        <div className="cs-row">
                          <div>
                            <div className="cs-label">PHONE</div>
                            <div className="cs-val cs-mono">{selectedCall.phone || '—'}</div>
                          </div>
                        </div>
                        {selectedCall.email && (
                          <div className="cs-row">
                            <div>
                              <div className="cs-label">EMAIL</div>
                              <div className="cs-val cs-mono">{selectedCall.email}</div>
                            </div>
                          </div>
                        )}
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
                        <div className="cs-text cs-text-strong">
                          {selectedCall.conclusion || '—'}
                        </div>
                      </div>

                      {/* ── Saved Text Transcript (No Audio) ── */}
                      <div className="cs-box">
                        <div className="cs-label flex items-center gap-1.5 mb-2">
                          <MessageSquare size={11} />
                          <span>CONVERSATION TRANSCRIPT</span>
                        </div>
                        {selectedCall.transcript && selectedCall.transcript.length > 0 ? (
                          <div className="max-h-64 overflow-y-auto space-y-2 pr-1">
                            {selectedCall.transcript.map((turn, idx) => (
                              <div
                                key={idx}
                                className={`rounded-lg px-2.5 py-2 text-xs leading-relaxed ${
                                  turn.role === 'user'
                                    ? 'bg-[#0A2540]/80 text-white border border-[#123b63]'
                                    : 'bg-white/5 text-slate-200 border border-white/10'
                                }`}
                              >
                                <span className="block text-[9px] uppercase tracking-wider font-bold mb-0.5 text-[#5eead4]">
                                  {turn.role === 'user' ? 'Caller' : 'Priya'}
                                </span>
                                {turn.content}
                              </div>
                            ))}
                          </div>
                        ) : (
                          <div className="cs-text">No transcript recorded.</div>
                        )}
                      </div>
                    </div>

                    <footer className="cs-foot">
                      {!readOnly && (
                        <button
                          type="button"
                          onClick={() => handleSendWhatsApp(selectedCall)}
                          className="cs-send"
                          title="Open formatted alert in WhatsApp"
                        >
                          <Send size={14} />
                          WhatsApp
                        </button>
                      )}
                      <button
                        type="button"
                        onClick={() => handleCopy(selectedCall)}
                        className="cs-icon-btn hover:text-[#22e5d0] hover:border-[#22e5d0]/40"
                        title={copied ? 'Copied!' : 'Copy summary'}
                        aria-label="Copy summary"
                      >
                        {copied ? <Check size={15} className="text-emerald-300" /> : <Copy size={15} />}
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