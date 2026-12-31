import { supabase } from './supabase'

export function getApiBase(): string {
  const raw = (import.meta.env.VITE_BACKEND_URL || 'localhost:8000').trim()
  if (/^https?:\/\//.test(raw)) return raw.replace(/\/$/, '')
  const proto = raw.includes('localhost') || raw.includes('127.0.0.1') ? 'http' : 'https'
  return `${proto}://${raw.replace(/\/$/, '')}`
}

export function getWsBase(): string {
  const raw = (import.meta.env.VITE_BACKEND_URL || 'localhost:8000').trim()
  const host = raw.replace(/^https?:\/\//, '').replace(/\/$/, '')
  const proto = host.includes('localhost') || host.includes('127.0.0.1') ? 'ws' : 'wss'
  return `${proto}://${host}`
}

export async function getAccessToken(): Promise<string> {
  const { data } = await supabase.auth.getSession()
  return data.session?.access_token || ''
}

export async function authFetch(path: string, init: RequestInit = {}): Promise<Response> {
  const token = await getAccessToken()
  if (!token) {
    throw new Error('Session expired. Please log in again.')
  }
  const headers = new Headers(init.headers || {})
  headers.set('Authorization', `Bearer ${token}`)
  if (init.body && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json')
  }
  return fetch(`${getApiBase()}${path}`, {
    ...init,
    headers,
  })
}

export interface UserProfile {
  id: string
  email: string
  full_name: string
  business_name: string
  onboarding_complete: boolean
  created_at: string
  last_active_at: string
}

export interface GlobalSettings {
  cost_per_minute: number
  value_per_lead: number
  updated_at?: string | null
}