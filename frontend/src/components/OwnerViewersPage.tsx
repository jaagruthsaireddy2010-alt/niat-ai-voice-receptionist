import React, { useCallback, useEffect, useState } from 'react'
import {
  ArrowLeft,
  Users,
  Search,
  RefreshCw,
  IndianRupee,
  Save,
  Eye,
  Check,
} from 'lucide-react'
import { authFetch } from '../lib_temp/api'
import CallDatabasePage from './CallDatabasePage'

interface ViewerRow {
  id: string
  full_name: string
  email: string
  business_name: string
  created_at: string
  last_active_at: string
  total_calls: number
  total_minutes: number
  leads: number
}

interface OwnerViewersPageProps {
  onBack: () => void
}

function formatDateTime(iso?: string): string {
  if (!iso) return '—'
  try {
    return new Date(iso).toLocaleString('en-IN', {
      day: '2-digit',
      month: 'short',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    })
  } catch {
    return '—'
  }
}

export default function OwnerViewersPage({ onBack }: OwnerViewersPageProps) {
  const [users, setUsers] = useState<ViewerRow[]>([])
  const [search, setSearch] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [viewingUserId, setViewingUserId] = useState<string | null>(null)

  const [costPerMinute, setCostPerMinute] = useState('1.60')
  const [valuePerLead, setValuePerLead] = useState('500')
  const [savingRates, setSavingRates] = useState(false)
  const [ratesSaved, setRatesSaved] = useState(false)

  const loadViewers = useCallback(async (queryText = '') => {
    setLoading(true)
    setError(null)
    try {
      const qs = queryText.trim() ? `?search=${encodeURIComponent(queryText.trim())}` : ''
      const res = await authFetch(`/api/owner/users${qs}`)
      if (!res.ok) {
        const body = await res.json().catch(() => ({}))
        throw new Error(body.detail || `Error ${res.status}`)
      }
      const data = await res.json()
      setUsers(Array.isArray(data.users) ? data.users : [])
      if (data.settings) {
        setCostPerMinute(String(data.settings.cost_per_minute ?? 1.6))
        setValuePerLead(String(data.settings.value_per_lead ?? 500))
      }
    } catch (err: any) {
      setError(err.message || 'Could not load viewers')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    loadViewers()
  }, [loadViewers])

  const handleSaveRates = async (e: React.FormEvent) => {
    e.preventDefault()
    const cpm = parseFloat(costPerMinute)
    const vpl = parseFloat(valuePerLead)
    if (Number.isNaN(cpm) || Number.isNaN(vpl) || cpm < 0 || vpl < 0) {
      setError('Enter valid non-negative numbers for rates.')
      return
    }
    setSavingRates(true)
    setError(null)
    try {
      const res = await authFetch('/api/owner/settings', {
        method: 'PUT',
        body: JSON.stringify({
          cost_per_minute: cpm,
          value_per_lead: vpl,
        }),
      })
      if (!res.ok) {
        const body = await res.json().catch(() => ({}))
        throw new Error(body.detail || `Save failed (${res.status})`)
      }
      setRatesSaved(true)
      setTimeout(() => setRatesSaved(false), 2000)
    } catch (err: any) {
      setError(err.message || 'Could not save rates')
    } finally {
      setSavingRates(false)
    }
  }

  if (viewingUserId) {
    return (
      <CallDatabasePage
        targetUserId={viewingUserId}
        readOnly
        onBack={() => setViewingUserId(null)}
      />
    )
  }

  return (
    <div className="min-h-screen bg-[#0B0F14] text-[#FDFBF7] flex flex-col">
      <header className="px-6 py-4 border-b border-[#1F2937] bg-[#0B0F14]/90 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-4">
          <button
            type="button"
            onClick={onBack}
            className="inline-flex items-center gap-2 px-3 py-1.5 rounded-full bg-[#111827] border border-[#1F2937] text-xs text-slate-300 hover:text-white hover:border-[#22e5d0]/40"
          >
            <ArrowLeft size={14} />
            Back
          </button>
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-[10px] bg-[#0B0F14] border border-[#3EB489]/50 flex items-center justify-center text-[#A7F3D0]">
              <Users size={17} />
            </div>
            <div>
              <h1 className="water-title">OWNER PANEL — VIEWERS</h1>
              <p className="text-[11px] text-[#A7F3D0]/60 uppercase tracking-widest">
                All Users, Read-Only Dashboards &amp; Global ROI Rates
              </p>
            </div>
          </div>
        </div>

        <button
          type="button"
          onClick={() => loadViewers(search)}
          className="inline-flex items-center gap-2 px-3 py-1.5 rounded-full bg-[#111827] border border-[#1F2937] text-xs text-slate-300 hover:text-white"
        >
          <RefreshCw size={13} className={loading ? 'animate-spin' : ''} />
          Refresh
        </button>
      </header>

      <main className="w-full max-w-6xl mx-auto px-4 py-6 space-y-5">
        {error && (
          <div className="bg-red-500/10 border border-red-500/30 rounded-xl px-4 py-3 text-sm text-red-200">
            {error}
          </div>
        )}

        {/* ── Global ROI Settings (Applies to Everyone) ── */}
        <form
          onSubmit={handleSaveRates}
          className="rounded-2xl bg-[#111827] border border-[#22e5d0]/25 p-5 flex flex-wrap items-end justify-between gap-4"
        >
          <div>
            <h2 className="text-sm font-semibold text-white flex items-center gap-2">
              <IndianRupee size={15} className="text-[#22e5d0]" />
              Global ROI Rates (Applies to All Users)
            </h2>
            <p className="text-xs text-slate-400 mt-0.5">
              Used to calculate Cost of Calls and Estimated Revenue on every dashboard.
            </p>
          </div>

          <div className="flex flex-wrap items-end gap-3">
            <div>
              <label className="block text-[10px] uppercase tracking-wider text-slate-400 mb-1">
                Cost per Minute (₹)
              </label>
              <input
                type="number"
                step="0.01"
                min="0"
                value={costPerMinute}
                onChange={e => setCostPerMinute(e.target.value)}
                className="w-36 rounded-lg bg-[#0B0F14] border border-white/15 px-3 py-2 text-sm text-white font-mono focus:outline-none focus:border-[#22e5d0]"
              />
            </div>

            <div>
              <label className="block text-[10px] uppercase tracking-wider text-slate-400 mb-1">
                Value per Lead (₹)
              </label>
              <input
                type="number"
                step="1"
                min="0"
                value={valuePerLead}
                onChange={e => setValuePerLead(e.target.value)}
                className="w-36 rounded-lg bg-[#0B0F14] border border-white/15 px-3 py-2 text-sm text-white font-mono focus:outline-none focus:border-[#22e5d0]"
              />
            </div>

            <button
              type="submit"
              disabled={savingRates}
              className="inline-flex items-center gap-2 px-4 py-2 rounded-lg text-xs font-semibold bg-teal-600 hover:bg-teal-500 text-white disabled:opacity-60"
            >
              {ratesSaved ? <Check size={14} /> : <Save size={14} />}
              {savingRates ? 'Saving...' : ratesSaved ? 'Saved!' : 'Save Rates'}
            </button>
          </div>
        </form>

        {/* ── Search Viewers ── */}
        <form
          onSubmit={e => {
            e.preventDefault()
            loadViewers(search)
          }}
          className="flex gap-2"
        >
          <div className="relative flex-1">
            <Search
              size={15}
              className="absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400"
            />
            <input
              type="text"
              value={search}
              onChange={e => setSearch(e.target.value)}
              placeholder="Search viewers by name, email, or business name..."
              className="w-full rounded-xl bg-[#111827] border border-[#1F2937] pl-10 pr-4 py-2.5 text-sm text-white focus:outline-none focus:border-[#22e5d0]/50"
            />
          </div>
          <button
            type="submit"
            className="px-4 py-2 rounded-xl bg-[#1F2937] hover:bg-[#374151] text-xs font-semibold text-white"
          >
            Search
          </button>
        </form>

        {/* ── Viewers Table ── */}
        <div className="rounded-2xl bg-[#111827] border border-[#1F2937] overflow-x-auto">
          <table className="w-full text-left border-collapse text-sm">
            <thead>
              <tr className="border-b border-[#1F2937] text-[11px] uppercase tracking-wider text-slate-400">
                <th className="px-4 py-3">Name</th>
                <th className="px-4 py-3">Email</th>
                <th className="px-4 py-3">Business</th>
                <th className="px-4 py-3">Joined</th>
                <th className="px-4 py-3">Last Active</th>
                <th className="px-4 py-3">Usage</th>
                <th className="px-4 py-3 text-right">Dashboard</th>
              </tr>
            </thead>
            <tbody>
              {loading && users.length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-4 py-8 text-center text-slate-400">
                    Loading viewers...
                  </td>
                </tr>
              ) : users.length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-4 py-8 text-center text-slate-400">
                    No users found.
                  </td>
                </tr>
              ) : (
                users.map(u => (
                  <tr
                    key={u.id}
                    onClick={() => setViewingUserId(u.id)}
                    className="border-b border-[#1F2937]/60 hover:bg-white/5 cursor-pointer transition-colors"
                  >
                    <td className="px-4 py-3 font-medium text-white">
                      {u.full_name || '—'}
                    </td>
                    <td className="px-4 py-3 text-slate-300 font-mono text-xs">{u.email}</td>
                    <td className="px-4 py-3 text-slate-300">{u.business_name || '—'}</td>
                    <td className="px-4 py-3 text-slate-400 text-xs">
                      {formatDateTime(u.created_at)}
                    </td>
                    <td className="px-4 py-3 text-slate-400 text-xs">
                      {formatDateTime(u.last_active_at)}
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-300 font-mono">
                      {u.total_calls} calls · {u.total_minutes.toFixed(1)}m · {u.leads} leads
                    </td>
                    <td className="px-4 py-3 text-right">
                      <button
                        type="button"
                        onClick={e => {
                          e.stopPropagation()
                          setViewingUserId(u.id)
                        }}
                        className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-[#22e5d0]/15 text-[#A7F3D0] border border-[#22e5d0]/40 text-xs font-semibold hover:bg-[#22e5d0]/25"
                      >
                        <Eye size={13} />
                        View
                      </button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </main>
    </div>
  )
}