/*
From Uiverse.io by akshat-patel28 - https://uiverse.io/akshat-patel28/rare-cobra-61
MIT License, Copyright (c) akshat-patel28 (Akshat Patel)
*/

import React, { useEffect, useRef, useState } from 'react'
import { supabase } from '../lib_temp/supabase'
import { authFetch, UserProfile } from '../lib_temp/api'
import './AuthScreens.css'

const OWNER_NOTICE =
  'The owner of this system can see your name, email, conversations with Priya and usage.'

export function LoginCard() {
  const [step, setStep] = useState<'email' | 'otp'>('email')
  const [email, setEmail] = useState('')
  const [digits, setDigits] = useState<string[]>(['', '', '', '', '', ''])
  const [cooldown, setCooldown] = useState(0)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [info, setInfo] = useState<string | null>(null)

  const inputRefs = useRef<Array<HTMLInputElement | null>>([])

  useEffect(() => {
    if (cooldown <= 0) return
    const timer = window.setInterval(() => {
      setCooldown(prev => (prev <= 1 ? 0 : prev - 1))
    }, 1000)
    return () => window.clearInterval(timer)
  }, [cooldown])

  const sendOtpCode = async (targetEmail: string) => {
    const clean = targetEmail.trim().toLowerCase()
    if (!clean || !clean.includes('@')) {
      setError('Please enter a valid Gmail address.')
      return
    }
    setLoading(true)
    setError(null)
    setInfo(null)
    try {
      const { error: otpError } = await supabase.auth.signInWithOtp({
        email: clean,
        options: {
          shouldCreateUser: true,
        },
      })
      if (otpError) throw otpError
      setEmail(clean)
      setDigits(['', '', '', '', '', ''])
      setStep('otp')
      setCooldown(60)
      setInfo(`6-digit code sent to ${clean}. Valid for 5 minutes.`)
      setTimeout(() => inputRefs.current[0]?.focus(), 50)
    } catch (err: any) {
      setError(err.message || 'Could not send code. Please try again.')
    } finally {
      setLoading(false)
    }
  }

  const handleEmailSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    await sendOtpCode(email)
  }

  const handleDigitChange = (idx: number, raw: string) => {
    const clean = raw.replace(/\D/g, '')
    if (!clean) {
      const next = [...digits]
      next[idx] = ''
      setDigits(next)
      return
    }

    if (clean.length > 1) {
      const pasted = clean.slice(0, 6).split('')
      const next = ['', '', '', '', '', '']
      pasted.forEach((ch, i) => {
        next[i] = ch
      })
      setDigits(next)
      const focusIndex = Math.min(pasted.length, 5)
      inputRefs.current[focusIndex]?.focus()
      return
    }

    const next = [...digits]
    next[idx] = clean
    setDigits(next)
    if (idx < 5) {
      inputRefs.current[idx + 1]?.focus()
    }
  }

  const handleDigitKeyDown = (idx: number, e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Backspace' && !digits[idx] && idx > 0) {
      inputRefs.current[idx - 1]?.focus()
    }
  }

  const handleOtpSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    const code = digits.join('')
    if (code.length !== 6) {
      setError('Please enter all 6 digits.')
      return
    }
    setLoading(true)
    setError(null)
    try {
      const { error: verifyError } = await supabase.auth.verifyOtp({
        email: email.trim().toLowerCase(),
        token: code,
        type: 'email',
      })
      if (verifyError) throw verifyError
    } catch (err: any) {
      setError(err.message || 'Invalid or expired code. Please try again.')
    } finally {
      setLoading(false)
    }
  }

  const handleGoogleLogin = async () => {
    setLoading(true)
    setError(null)
    try {
      const { error: oauthError } = await supabase.auth.signInWithOAuth({
        provider: 'google',
        options: {
          redirectTo: window.location.origin,
        },
      })
      if (oauthError) throw oauthError
    } catch (err: any) {
      setError(err.message || 'Google login failed.')
      setLoading(false)
    }
  }

  return (
    <div className="priya-auth-screen">
      <div className="priya-auth-card">
        {step === 'email' ? (
          <>
            <p className="priya-auth-title">Welcome back</p>
            <p className="priya-auth-subtitle">Sign in to talk to Priya and view your dashboard</p>

            <form className="priya-auth-form" onSubmit={handleEmailSubmit}>
              <input
                type="email"
                className="priya-auth-input"
                placeholder="Gmail address"
                value={email}
                onChange={e => setEmail(e.target.value)}
                autoComplete="email"
                required
              />

              {error && <p className="priya-auth-error">{error}</p>}
              {info && <p className="priya-auth-info">{info}</p>}

              <button type="submit" className="priya-auth-btn" disabled={loading}>
                {loading ? 'Sending code...' : 'Send 6-digit code'}
              </button>
            </form>

            <div className="priya-auth-divider">or</div>

            <div className="priya-auth-buttons">
              <button
                type="button"
                className="priya-auth-google-btn"
                onClick={handleGoogleLogin}
                disabled={loading}
              >
                <svg
                  stroke="currentColor"
                  fill="currentColor"
                  strokeWidth="0"
                  version="1.1"
                  x="0px"
                  y="0px"
                  className="priya-auth-google-icon"
                  viewBox="0 0 48 48"
                  height="1em"
                  width="1em"
                  xmlns="http://www.w3.org/2000/svg"
                >
                  <path
                    fill="#FFC107"
                    d="M43.611,20.083H42V20H24v8h11.303c-1.649,4.657-6.08,8-11.303,8c-6.627,0-12-5.373-12-12 c0-6.627,5.373-12,12-12c3.059,0,5.842,1.154,7.961,3.039l5.657-5.657C34.046,6.053,29.268,4,24,4C12.955,4,4,12.955,4,24 c0,11.045,8.955,20,20,20c11.045,0,20-8.955,20-20C44,22.659,43.862,21.35,43.611,20.083z"
                  />
                  <path
                    fill="#FF3D00"
                    d="M6.306,14.691l6.571,4.819C14.655,15.108,18.961,12,24,12c3.059,0,5.842,1.154,7.961,3.039l5.657-5.657 C34.046,6.053,29.268,4,24,4C16.318,4,9.656,8.337,6.306,14.691z"
                  />
                  <path
                    fill="#4CAF50"
                    d="M24,44c5.166,0,9.86-1.977,13.409-5.192l-6.19-5.238C29.211,35.091,26.715,36,24,36 c-5.202,0-9.619-3.317-11.283-7.946l-6.522,5.025C9.505,39.556,16.227,44,24,44z"
                  />
                  <path
                    fill="#1976D2"
                    d="M43.611,20.083H42V20H24v8h11.303c-0.792,2.237-2.231,4.166-4.087,5.571 c0.001-0.001,0.002-0.001,0.003-0.002l6.19,5.238C36.971,39.205,44,34,44,24C44,22.659,43.862,21.35,43.611,20.083z"
                  />
                </svg>
                <span>Log in with Google</span>
              </button>
            </div>
          </>
        ) : (
          <>
            <p className="priya-auth-title">Enter code</p>
            <p className="priya-auth-subtitle">
              We sent a 6-digit code to <strong>{email}</strong>
            </p>

            <form className="priya-auth-form" onSubmit={handleOtpSubmit}>
              <div className="priya-auth-otp-row">
                {digits.map((digit, idx) => (
                  <input
                    key={idx}
                    ref={el => {
                      inputRefs.current[idx] = el
                    }}
                    type="text"
                    inputMode="numeric"
                    autoComplete={idx === 0 ? 'one-time-code' : 'off'}
                    maxLength={6}
                    className="priya-auth-otp-box"
                    value={digit}
                    onChange={e => handleDigitChange(idx, e.target.value)}
                    onKeyDown={e => handleDigitKeyDown(idx, e)}
                    aria-label={`Digit ${idx + 1}`}
                  />
                ))}
              </div>

              {error && <p className="priya-auth-error">{error}</p>}
              {info && <p className="priya-auth-info">{info}</p>}

              <button type="submit" className="priya-auth-btn" disabled={loading}>
                {loading ? 'Verifying...' : 'Verify & Log in'}
              </button>
            </form>

            <div className="priya-auth-link-row">
              <button
                type="button"
                className="priya-auth-link-btn"
                onClick={() => {
                  setStep('email')
                  setError(null)
                  setInfo(null)
                }}
              >
                Change email
              </button>

              <button
                type="button"
                className="priya-auth-link-btn"
                disabled={cooldown > 0 || loading}
                onClick={() => sendOtpCode(email)}
              >
                {cooldown > 0 ? `Send another (${cooldown}s)` : 'Send another'}
              </button>
            </div>
          </>
        )}

        <p className="priya-auth-notice">{OWNER_NOTICE}</p>
      </div>
    </div>
  )
}

interface OnboardingCardProps {
  profile: UserProfile
  onComplete: (updated: UserProfile) => void
  onSignOut: () => void
}

export function OnboardingCard({ profile, onComplete, onSignOut }: OnboardingCardProps) {
  const [fullName, setFullName] = useState(profile.full_name || '')
  const [businessName, setBusinessName] = useState(profile.business_name || '')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!fullName.trim() || !businessName.trim()) {
      setError('Please enter both your name and business name.')
      return
    }
    setLoading(true)
    setError(null)
    try {
      const res = await authFetch('/api/me/profile', {
        method: 'POST',
        body: JSON.stringify({
          full_name: fullName.trim(),
          business_name: businessName.trim(),
        }),
      })
      if (!res.ok) {
        const body = await res.json().catch(() => ({}))
        throw new Error(body.detail || `Save failed (${res.status})`)
      }
      const data = await res.json()
      onComplete(data.profile)
    } catch (err: any) {
      setError(err.message || 'Could not save details.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="priya-auth-screen">
      <div className="priya-auth-card">
        <p className="priya-auth-title">One quick step</p>
        <p className="priya-auth-subtitle">
          Tell us your name and business name to open your Priya dashboard.
        </p>

        <form className="priya-auth-form" onSubmit={handleSubmit}>
          <div>
            <label className="priya-auth-field-label">Your Name</label>
            <input
              type="text"
              className="priya-auth-input"
              placeholder="e.g. Rahul Sharma"
              value={fullName}
              onChange={e => setFullName(e.target.value)}
              required
            />
          </div>

          <div>
            <label className="priya-auth-field-label">Business Name</label>
            <input
              type="text"
              className="priya-auth-input"
              placeholder="e.g. FitLife Gym"
              value={businessName}
              onChange={e => setBusinessName(e.target.value)}
              required
            />
          </div>

          {error && <p className="priya-auth-error">{error}</p>}

          <button type="submit" className="priya-auth-btn" disabled={loading}>
            {loading ? 'Saving...' : 'Continue to Priya'}
          </button>
        </form>

        <div className="priya-auth-link-row" style={{ justifyContent: 'center' }}>
          <button type="button" className="priya-auth-link-btn" onClick={onSignOut}>
            Sign out ({profile.email})
          </button>
        </div>

        <p className="priya-auth-notice">{OWNER_NOTICE}</p>
      </div>
    </div>
  )
}