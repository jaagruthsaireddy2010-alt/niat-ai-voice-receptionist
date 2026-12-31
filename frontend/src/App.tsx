import React, { useCallback, useEffect, useState } from 'react'
import type { Session } from '@supabase/supabase-js'
import { supabase } from './lib_temp/supabase'
import { authFetch, UserProfile } from './lib_temp/api'
import { LoginCard, OnboardingCard } from './components/AuthScreens'
import VoiceAssistant from './components/VoiceAssistant'
import OwnerViewersPage from './components/OwnerViewersPage'

function App() {
  const [session, setSession] = useState<Session | null>(null)
  const [authReady, setAuthReady] = useState(false)
  const [profile, setProfile] = useState<UserProfile | null>(null)
  const [isOwner, setIsOwner] = useState(false)
  const [loadingProfile, setLoadingProfile] = useState(false)
  const [profileError, setProfileError] = useState<string | null>(null)
  const [showViewers, setShowViewers] = useState(false)

  useEffect(() => {
    supabase.auth.getSession().then(({ data }) => {
      setSession(data.session)
      setAuthReady(true)
    })

    const { data: listener } = supabase.auth.onAuthStateChange((_event, nextSession) => {
      setSession(nextSession)
      setAuthReady(true)
      if (!nextSession) {
        setProfile(null)
        setIsOwner(false)
        setShowViewers(false)
      }
    })

    return () => listener.subscription.unsubscribe()
  }, [])

  const fetchMyProfile = useCallback(async () => {
    if (!session) return
    setLoadingProfile(true)
    setProfileError(null)
    try {
      const res = await authFetch('/api/me')
      if (!res.ok) {
        const body = await res.json().catch(() => ({}))
        throw new Error(body.detail || `Backend returned ${res.status}`)
      }
      const data = await res.json()
      setProfile(data.profile)
      setIsOwner(Boolean(data.is_owner))
    } catch (err: any) {
      setProfileError(err.message || 'Could not reach backend server.')
    } finally {
      setLoadingProfile(false)
    }
  }, [session])

  useEffect(() => {
    if (session) {
      fetchMyProfile()
    }
  }, [session, fetchMyProfile])

  const handleSignOut = async () => {
    await supabase.auth.signOut()
    window.location.hash = ''
    setShowViewers(false)
  }

  if (!authReady || (session && loadingProfile && !profile)) {
    return (
      <div className="min-h-screen bg-[#0B0F14] text-slate-300 flex items-center justify-center text-sm">
        Loading Priya...
      </div>
    )
  }

  if (!session) {
    return <LoginCard />
  }

  if (profileError && !profile) {
    return (
      <div className="min-h-screen bg-[#0B0F14] text-slate-200 flex flex-col items-center justify-center gap-4 p-6 text-center">
        <p className="text-sm text-red-300 max-w-md">{profileError}</p>
        <div className="flex gap-3">
          <button
            type="button"
            onClick={fetchMyProfile}
            className="px-4 py-2 rounded-lg bg-teal-600 text-white text-xs font-semibold"
          >
            Retry
          </button>
          <button
            type="button"
            onClick={handleSignOut}
            className="px-4 py-2 rounded-lg bg-white/10 text-slate-300 text-xs"
          >
            Sign out
          </button>
        </div>
      </div>
    )
  }

  if (profile && !profile.onboarding_complete) {
    return (
      <OnboardingCard
        profile={profile}
        onComplete={updated => setProfile(updated)}
        onSignOut={handleSignOut}
      />
    )
  }

  if (!profile) {
    return null
  }

  if (isOwner && showViewers) {
    return <OwnerViewersPage onBack={() => setShowViewers(false)} />
  }

  return (
    <div className="min-h-screen bg-gradient-to-br from-gray-950 via-purple-950/20 to-gray-950">
      <VoiceAssistant
        profile={profile}
        isOwner={isOwner}
        onOpenViewers={() => setShowViewers(true)}
        onSignOut={handleSignOut}
      />
    </div>
  )
}

export default App