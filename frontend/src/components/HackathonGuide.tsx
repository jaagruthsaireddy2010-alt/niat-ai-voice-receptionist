import React, { useState } from 'react'
import {
  BookOpen,
  Mic,
  ArrowRight,
  Sparkles,
  Cpu,
  Layers,
  AlertTriangle,
  CheckCircle2,
  X,
  Wrench,
  MessageSquareQuote,
  ChevronDown,
  ChevronUp,
  PanelLeftClose,
} from 'lucide-react'
import './HackathonGuide.css'

interface EntryGateProps {
  onOpenReadme: () => void
}

export const EntryGateOverlay: React.FC<EntryGateProps> = ({ onOpenReadme }) => (
  <div className="hg-backdrop" role="dialog" aria-modal="true" aria-label="Welcome Judge">
    <div className="hg-gate-box">
      <div className="hg-gate-badge">
        <Sparkles size={13} />
        NIAT Solvers League Submission · Jaagruthsai Reddy J P
      </div>

      <button type="button" onClick={onOpenReadme} className="hg-red-btn">
        <BookOpen size={18} />
        <span>READ ME BEFORE GETTING STARTED</span>
      </button>

      <p className="hg-pc-note">
        Use a PC / Laptop for the best experience.
      </p>

      <p className="hg-gate-sub">
        A 30-second guide on how to talk to <strong className="text-white">Priya</strong>, test live interruptions,
        and explore the automated Call Database.
      </p>
    </div>
  </div>
)

interface ReadmeModalProps {
  onClose: () => void
}

export const JudgeReadmeModal: React.FC<ReadmeModalProps> = ({ onClose }) => (
  <div className="hg-backdrop" role="dialog" aria-modal="true" aria-label="Judge README Guide">
    <div className="hg-modal-frame">
      <div className="hg-modal">
        {/* Header */}
        <div className="hg-modal-head">
          <div className="flex items-center gap-3 min-w-0">
            <div className="w-9 h-9 rounded-xl bg-red-500/15 border border-red-400/40 flex items-center justify-center text-red-300 shrink-0">
              <BookOpen size={18} />
            </div>
            <div className="min-w-0">
              <h2 className="text-sm font-bold tracking-wide text-white uppercase truncate">
                Judge Quick-Start README
              </h2>
              <p className="text-[11px] text-[#5eead4] tracking-wider uppercase truncate">
                Real-Time Multilingual AI Voice Receptionist
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-2 rounded-lg text-slate-400 hover:text-white hover:bg-white/10 transition-colors shrink-0"
            aria-label="Close README"
          >
            <X size={16} />
          </button>
        </div>

        {/* Scrollable Body */}
        <div className="hg-modal-body">
          {/* Greeting + Sample Business Clarification */}
          <div className="hg-hero">
            <h3 className="text-base font-bold text-white mb-1.5">
              Hello, NIAT Solvers League Judge! 👋
            </h3>
            <p className="text-[13.5px] text-slate-200 leading-relaxed">
              Welcome to <strong className="text-[#A7F3D0]">Priya</strong> — a production-grade, real-time AI Voice Receptionist
              built for local businesses.{' '}
              <strong className="text-amber-300">
                Note: &ldquo;FitLife Gym&rdquo; is used purely as a sample demo business and is not an actually deployed client.
              </strong>{' '}
              The entire architecture is config-driven and can be adapted in minutes to any clinic, gym, salon, or service business.
            </p>
          </div>

          {/* Simple Operating Steps */}
          <div>
            <div className="hg-section-title">
              <Mic size={14} /> How to Operate &amp; Act in Front of the System
            </div>
            <div className="hg-steps">
              <div className="hg-step">
                <span className="hg-step-num">1</span>
                <div className="text-[13px] text-slate-200 leading-relaxed">
                  <strong className="text-white">Act Like a Real Customer:</strong> Pretend you are a real client calling a gym
                  to inquire about memberships, ask about timings/injuries, or{' '}
                  <strong className="text-[#A7F3D0]">book an appointment / trial session</strong>. You can use the{' '}
                  <strong className="text-white">Demo FAQs</strong> panel anytime during the call!
                </div>
              </div>

              <div className="hg-step">
                <span className="hg-step-num">2</span>
                <div className="text-[13px] text-slate-200 leading-relaxed">
                  <strong className="text-white">Start the Call:</strong> Click the round{' '}
                  <strong className="text-[#A7F3D0]">Microphone button</strong> inside <em>Connection Matrix</em> and allow browser mic access.
                  Priya will greet you automatically.
                </div>
              </div>

              <div className="hg-step">
                <span className="hg-step-num">3</span>
                <div className="text-[13px] text-slate-200 leading-relaxed">
                  <strong className="text-white">Pick Any Language:</strong> Say <em>&ldquo;English&rdquo;</em> — or test native multilingual voice by saying{' '}
                  <em>&ldquo;Hindi&rdquo;</em>, <em>&ldquo;Telugu&rdquo;</em>, <em>&ldquo;Kannada&rdquo;</em>, <em>&ldquo;Tamil&rdquo;</em>,{' '}
                  <em>&ldquo;Marathi&rdquo;</em>, or <em>&ldquo;Bengali&rdquo;</em>.
                </div>
              </div>

              <div className="hg-step">
                <span className="hg-step-num">4</span>
                <div className="text-[13px] text-slate-200 leading-relaxed">
                  <strong className="text-white">Test Live Interruption (Barge-In):</strong> Speak directly over Priya while she is talking —
                  she stops speaking instantly and listens to your new question without crashing.
                </div>
              </div>

              <div className="hg-step">
                <span className="hg-step-num">5</span>
                <div className="text-[13px] text-slate-200 leading-relaxed">
                  <strong className="text-white">Watch the Post-Call Magic:</strong> Complete the booking (or click Stop).
                  Once details are extracted, the top-right <strong className="text-[#5eead4]">INFO</strong> button lights up with a teal glow —
                  click it to slide open the Call Summary. Then click the <strong className="text-[#5eead4]">Database icon</strong> beside it
                  to view every saved call as an interactive glowing capsule!
                </div>
              </div>
            </div>
          </div>

          {/* Core Features */}
          <div>
            <div className="hg-section-title">
              <Sparkles size={14} /> Key Engineering Features
            </div>
            <div className="hg-grid-2">
              <div className="hg-feature-card">
                <div className="text-xs font-bold text-[#5eead4] mb-1">7-Language Live Voice</div>
                <p className="text-[12px] text-slate-300 leading-relaxed">
                  Seamless switching across English, Hindi, Telugu, Tamil, Kannada, Marathi, and Bengali with native scripts &amp; voice routing.
                </p>
              </div>
              <div className="hg-feature-card">
                <div className="text-xs font-bold text-sky-300 mb-1">Sub-1.5s Streaming Pipeline</div>
                <p className="text-[12px] text-slate-300 leading-relaxed">
                  Concurrent token-to-clause streaming synthesizes sentence 1 while the LLM is still generating sentence 2.
                </p>
              </div>
              <div className="hg-feature-card">
                <div className="text-xs font-bold text-violet-300 mb-1">Sub-Millisecond Local RAG</div>
                <p className="text-[12px] text-slate-300 leading-relaxed">
                  Zero-latency BM25 retrieval grounds every answer in verified business FAQs without hallucinations.
                </p>
              </div>
              <div className="hg-feature-card">
                <div className="text-xs font-bold text-amber-300 mb-1">Smart 10-Digit Phone Parser</div>
                <p className="text-[12px] text-slate-300 leading-relaxed">
                  Understands Indian spoken digits (&ldquo;double seven six double zero...&rdquo;), switches STT to phone mode, and verifies all 10 digits.
                </p>
              </div>
              <div className="hg-feature-card">
                <div className="text-xs font-bold text-emerald-300 mb-1">Auto Lead Scoring &amp; Hangup</div>
                <p className="text-[12px] text-slate-300 leading-relaxed">
                  Classifies callers as Urgent, Hot, or Normal, auto-ends with a 3s cancelable countdown, and handles 15s silence gracefully.
                </p>
              </div>
              <div className="hg-feature-card">
                <div className="text-xs font-bold text-pink-300 mb-1">SQLite Call Capsule Database</div>
                <p className="text-[12px] text-slate-300 leading-relaxed">
                  Persists every call with sequential Call #, Date, Time, Duration, Intent, Priority, and Summary in a dedicated searchable view.
                </p>
              </div>
            </div>
          </div>

          {/* Tech Stack & End-to-End Pipeline */}
          <div>
            <div className="hg-section-title">
              <Cpu size={14} /> Real-Time Pipeline
            </div>
            <div className="hg-pipeline">
              <span className="hg-pipe-node">Browser Mic (16kHz PCM)</span>
              <ArrowRight size={14} className="text-slate-500" />
              <span className="hg-pipe-node">FastAPI Async WebSockets</span>
              <ArrowRight size={14} className="text-slate-500" />
              <span className="hg-pipe-node">Deepgram Nova-3 (STT)</span>
              <ArrowRight size={14} className="text-slate-500" />
              <span className="hg-pipe-node">Local BM25 RAG + Phone Parser</span>
              <ArrowRight size={14} className="text-slate-500" />
              <span className="hg-pipe-node">Groq LLM Streaming</span>
              <ArrowRight size={14} className="text-slate-500" />
              <span className="hg-pipe-node">Smallest.ai Lightning TTS (24kHz)</span>
              <ArrowRight size={14} className="text-slate-500" />
              <span className="hg-pipe-node">React + TypeScript + SQLite</span>
            </div>
            <p className="text-[11.5px] text-slate-400 mt-2 flex items-center gap-1.5">
              <Layers size={13} className="text-[#5eead4] shrink-0" />
              Also Twilio-ready (<code className="text-slate-300">/voice</code> &amp; <code className="text-slate-300">/tw-media</code>) for live PSTN phone calls at 8kHz μ-law.
            </p>
          </div>

          {/* Sources & Tools Used */}
          <div>
            <div className="hg-section-title">
              <Wrench size={14} /> Sources, Models &amp; Tools Used
            </div>
            <div className="hg-sources-grid">
              <div className="hg-source-item">
                <span className="hg-source-label">UI Design &amp; Styling</span>
                <span className="hg-source-val">Uiverse.io, Tailwind CSS, Lucide Icons</span>
              </div>
              <div className="hg-source-item">
                <span className="hg-source-label">Coding &amp; AI Dev Tools</span>
                <span className="hg-source-val">Gemini, Google Antigravity, Cursor</span>
              </div>
              <div className="hg-source-item">
                <span className="hg-source-label">Speech-to-Text (STT)</span>
                <span className="hg-source-val">Deepgram Nova-3 (Streaming WebSocket)</span>
              </div>
              <div className="hg-source-item">
                <span className="hg-source-label">Text-to-Speech (TTS)</span>
                <span className="hg-source-val">Smallest.ai Lightning (24kHz Multilingual)</span>
              </div>
              <div className="hg-source-item">
                <span className="hg-source-label">LLM Inference</span>
                <span className="hg-source-val">Groq (GPT-OSS 20B / 120B) &amp; OpenRouter</span>
              </div>
              <div className="hg-source-item">
                <span className="hg-source-label">Backend, RAG &amp; Database</span>
                <span className="hg-source-val">FastAPI, Python AsyncIO, Local BM25 RAG, SQLite</span>
              </div>
              <div className="hg-source-item">
                <span className="hg-source-label">Frontend Framework</span>
                <span className="hg-source-val">React 18, TypeScript, Vite, Web Audio API</span>
              </div>
              <div className="hg-source-item">
                <span className="hg-source-label">Telephony Integration</span>
                <span className="hg-source-val">Twilio Media Streams (8kHz μ-law)</span>
              </div>
            </div>

            <div className="hg-disclaimer-box">
              <strong className="text-amber-200">Disclaimer:</strong> Everything in this project was built and powered using{' '}
              <strong>free-tier API credits</strong>, <strong>student offer subscriptions</strong>, and{' '}
              <strong>open-source tools &amp; code</strong>.
            </div>
          </div>

          {/* Theme — Wildcard: Problem, Solution & Future Growth */}
          <div>
            <div className="hg-section-title">
              <Sparkles size={14} /> Theme — Wildcard
            </div>
            <div className="p-4 rounded-2xl bg-slate-900/80 border border-teal-400/25 flex flex-col gap-3 text-[13px] text-slate-200 leading-relaxed">
              <div>
                <div className="text-[11px] font-bold uppercase tracking-wider text-[#5eead4] mb-1">
                  The Real-World Problem
                </div>
                <p>
                  Most local service businesses — gyms, dental clinics, diagnostic labs, and salons — still run on a single front-desk phone.
                  During rush hours, evenings, or weekends, calls regularly go unanswered while staff attend to walk-in visitors.
                  Callers in Indian cities also switch comfortably across English, Hindi, Kannada, Telugu, or Tamil, and rigid IVR menus
                  (&ldquo;Press 1 for timings&rdquo;) usually make them hang up and dial the next listing on Google Maps.
                </p>
              </div>

              <div>
                <div className="text-[11px] font-bold uppercase tracking-wider text-sky-300 mb-1">
                  What This System Solves
                </div>
                <p>
                  Priya answers on the first ring 24/7 in 7 Indian languages, responds strictly from verified business documents,
                  stops immediately when interrupted, validates 10-digit Indian phone numbers accurately, and logs structured lead
                  summaries into a searchable database — eliminating missed leads without adding front-desk overhead.
                </p>
              </div>

              <div>
                <div className="text-[11px] font-bold uppercase tracking-wider text-violet-300 mb-1">
                  Why It Will Grow
                </div>
                <p>
                  Voice inference and streaming TTS costs have fallen sharply while response latency has finally crossed the natural
                  conversation threshold (~1–1.5s). In markets like India, customers strongly prefer quick phone calls over filling out
                  web forms or typing into chatbots. Because the backend is config-driven, onboarding a new clinic, studio, or business
                  requires swapping only a config and FAQ file — giving this architecture a clear path from a single demo to real multi-business adoption.
                </p>
              </div>
            </div>
          </div>

          {/* Theme — Wildcard: Problem, Solution & Future Growth */}
          <div>
            <div className="hg-section-title">
              <Sparkles size={14} /> Theme — Wildcard
            </div>
            <div className="p-4 rounded-2xl bg-slate-900/80 border border-teal-400/25 flex flex-col gap-3 text-[13px] text-slate-200 leading-relaxed">
              <div>
                <div className="text-[11px] font-bold uppercase tracking-wider text-[#5eead4] mb-1">
                  The Real-World Problem
                </div>
                <p>
                  Most local service businesses — gyms, dental clinics, diagnostic labs, and salons — still run on a single front-desk phone.
                  During rush hours, evenings, or weekends, calls regularly go unanswered while staff attend to walk-in visitors.
                  Callers in Indian cities also switch comfortably across English, Hindi, Kannada, Telugu, or Tamil, and rigid IVR menus
                  (&ldquo;Press 1 for timings&rdquo;) usually make them hang up and dial the next listing on Google Maps.
                </p>
              </div>

              <div>
                <div className="text-[11px] font-bold uppercase tracking-wider text-sky-300 mb-1">
                  What This System Solves
                </div>
                <p>
                  Priya answers on the first ring 24/7 in 7 Indian languages, responds strictly from verified business documents,
                  stops immediately when interrupted, validates 10-digit Indian phone numbers accurately, and logs structured lead
                  summaries into a searchable database — eliminating missed leads without adding front-desk overhead.
                </p>
              </div>

              <div>
                <div className="text-[11px] font-bold uppercase tracking-wider text-violet-300 mb-1">
                  Why It Will Grow
                </div>
                <p>
                  Voice inference and streaming TTS costs have fallen sharply while response latency has finally crossed the natural
                  conversation threshold (~1–1.5s). In markets like India, customers strongly prefer quick phone calls over filling out
                  web forms or typing into chatbots. Because the backend is config-driven, onboarding a new clinic, studio, or business
                  requires swapping only a config and FAQ file — giving this architecture a clear path from a single demo to real multi-business adoption.
                </p>
              </div>
            </div>
          </div>

          {/* Finals Closing Pitch */}
          <div className="hg-finals-note">
            <p className="text-[13.5px] text-slate-100 leading-relaxed">
              <strong className="text-white">A Note to the Panel:</strong> There is a lot more engineering happening under the hood —
              from concurrent TTS queue workers and barge-in RMS detection to Twilio telephony streaming and multi-tenant scalability for real clinics and gyms.{' '}
              <strong className="text-[#A7F3D0]">
                I would truly appreciate the opportunity to advance to the NIAT Solvers League Finals, where I can demonstrate this system working live on actual phone calls in front of you.
              </strong>{' '}
              Thank you for trying Priya!
            </p>
          </div>
        </div>

        {/* Footer */}
        <div className="hg-modal-foot">
          <div className="hg-foot-meta">
            <span>You can reopen this guide anytime from the top header.</span>
            <span>Started creating on November 15, taking part in the NIAT Solvers League.</span>
          </div>
          <button type="button" onClick={onClose} className="hg-proceed-btn">
            <span>I&apos;ve Read This — Enter App</span>
            <ArrowRight size={15} />
          </button>
        </div>
      </div>
    </div>
  </div>
)

interface MicConfirmModalProps {
  onConfirmYes: () => void
  onOpenReadmeNo: () => void
}

export const MicConfirmModal: React.FC<MicConfirmModalProps> = ({
  onConfirmYes,
  onOpenReadmeNo,
}) => (
  <div className="hg-backdrop" role="dialog" aria-modal="true" aria-label="Confirm README Read">
    <div className="hg-confirm-card">
      <div className="w-12 h-12 rounded-2xl bg-red-500/15 border border-red-400/45 text-red-400 flex items-center justify-center mx-auto mb-4 shadow-[0_0_20px_rgba(239,68,68,0.28)]">
        <AlertTriangle size={22} />
      </div>
      <h3 className="text-base font-bold text-white mb-2">
        Before Starting the Microphone
      </h3>
      <p className="text-[13px] text-slate-300 leading-relaxed mb-6">
        Have you read the <strong className="text-white">README guide</strong> properly so you know how to act as a caller and test all features?
      </p>

      <div className="flex flex-col sm:flex-row items-center justify-center gap-3">
        <button
          type="button"
          onClick={onOpenReadmeNo}
          className="w-full sm:w-auto px-5 py-2.5 rounded-full text-xs font-bold uppercase tracking-wider text-red-200 bg-red-500/15 border border-red-400/50 hover:bg-red-500/25 hover:shadow-[0_0_16px_rgba(239,68,68,0.35)] transition-all cursor-pointer"
        >
          No — Open README
        </button>
        <button
          type="button"
          onClick={onConfirmYes}
          className="w-full sm:w-auto inline-flex items-center justify-center gap-1.5 px-5 py-2.5 rounded-full text-xs font-bold uppercase tracking-wider text-[#042f2e] bg-gradient-to-r from-[#22e5d0] to-[#34d399] hover:brightness-110 shadow-[0_0_18px_rgba(34,229,208,0.35)] transition-all cursor-pointer"
        >
          <CheckCircle2 size={14} />
          Yes — Start Call
        </button>
      </div>
    </div>
  </div>
)

/* ---- Left-Side Demo FAQ Sidebar ---- */
interface DemoFaqItem {
  tag?: string
  text: string
}

interface DemoFaqSection {
  id: string
  title: string
  items: DemoFaqItem[]
}

const DEMO_FAQ_SECTIONS: DemoFaqSection[] = [
  {
    id: 'membership',
    title: '1. Membership & Trials',
    items: [
      { text: '"Hi, I\'m interested in joining the gym. Do you have a free trial?"' },
      { text: '"How much does a monthly membership cost, and is there an annual discount?"' },
      { text: '"I\'m a student. Do you offer any promotional discounts on your memberships?"' },
    ],
  },
  {
    id: 'scheduling',
    title: '2. Personal Training & Classes',
    items: [
      { text: '"I want to book a personal training session for tomorrow morning."' },
      { text: '"Wait, actually, I have a meeting tomorrow. Can we move that to Thursday at 6:00 PM instead?"' },
      { text: '"Do you have any Yoga classes on Saturday mornings? I\'d like to book a spot for two people."' },
    ],
  },
  {
    id: 'specialized',
    title: '3. Specialized Services',
    items: [
      { text: '"My back has been hurting since my last workout. Do you have a physical therapist I can see today?"' },
      { text: '"I\'m looking for nutrition coaching. How long are the sessions and what\'s the price?"' },
      { text: '"Do you have anything for kids? My 7-year-old wants to start being active."' },
    ],
  },
  {
    id: 'logistics',
    title: '4. Logistics & Facilities',
    items: [
      { text: '"What time do you open on Sundays? I like to workout early."' },
      { text: '"Is the gym very crowded around 7:00 PM on weekdays?"' },
      { text: '"Where exactly are you located in Bangalore? Is there member parking?"' },
    ],
  },
  {
    id: 'medical',
    title: '5. Medical & Emergency',
    items: [
      { text: '"I think I just pulled a muscle in my leg. Can I speak to someone about a same-day assessment?"' },
      { text: '"Do you accept insurance for your physiotherapy sessions?"' },
    ],
  },
  {
    id: 'stress',
    title: '6. Pitch-Winning Stress Tests 🏆',
    items: [
      {
        tag: 'The Correction',
        text: '"Book me for a trial session on Tuesday... actually, no, make that Wednesday. And wait—who am I speaking with again?"',
      },
      {
        tag: 'The Interrupt (speak over Priya)',
        text: '"Actually, before we continue, can you tell me if the swimming pool is included in the membership?"',
      },
      {
        tag: 'The Goal-Oriented',
        text: '"I want to lose 5 kilos before my wedding in two months. What do you recommend?"',
      },
      {
        tag: 'The Personality Check',
        text: '"You sound very enthusiastic, Priya! How are you doing today?"',
      },
    ],
  },
]

interface DemoFaqSidebarProps {
  isOpen: boolean
  onToggle: (open: boolean) => void
}

export const DemoFaqSidebar: React.FC<DemoFaqSidebarProps> = ({ isOpen, onToggle }) => {
  const [openSection, setOpenSection] = useState<string>('membership')

  if (!isOpen) {
    return (
      <button
        type="button"
        onClick={() => onToggle(true)}
        className="faq-dock-toggle"
        title="Open Demo FAQs & Test Prompts"
      >
        <MessageSquareQuote size={14} />
        <span>Demo FAQs</span>
      </button>
    )
  }

  return (
    <aside className="faq-sidebar" aria-label="Demo FAQs and Sample Prompts">
      <div className="faq-sidebar-head">
        <div className="flex items-center gap-2 min-w-0">
          <MessageSquareQuote size={15} className="text-[#5eead4] shrink-0" />
          <div className="min-w-0">
            <div className="text-[11px] font-bold uppercase tracking-wider text-white truncate">
              Demo FAQs · Try Saying
            </div>
            <div className="text-[10px] text-[#5eead4] truncate">
              Sample: FitLife Gym
            </div>
          </div>
        </div>
        <button
          type="button"
          onClick={() => onToggle(false)}
          className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-white/10 transition-colors cursor-pointer"
          title="Collapse FAQ Panel"
        >
          <PanelLeftClose size={15} />
        </button>
      </div>

      <div className="faq-sidebar-body">
        {DEMO_FAQ_SECTIONS.map((sec) => {
          const expanded = openSection === sec.id
          return (
            <div key={sec.id} className="faq-cat-card">
              <button
                type="button"
                onClick={() => setOpenSection(expanded ? '' : sec.id)}
                className="faq-cat-btn"
              >
                <span>{sec.title}</span>
                {expanded ? (
                  <ChevronUp size={14} className="text-[#5eead4] shrink-0" />
                ) : (
                  <ChevronDown size={14} className="text-slate-400 shrink-0" />
                )}
              </button>
              {expanded && (
                <div className="faq-prompt-list">
                  {sec.items.map((item, idx) => (
                    <div key={idx} className="faq-prompt-item">
                      {item.tag && <div className="faq-prompt-tag">{item.tag}</div>}
                      <div>{item.text}</div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )
        })}
      </div>
    </aside>
  )
}
interface MicSelectModalProps {
  onSelectFromDropdown: () => void
  onUseDefaultAndStart: () => void
}

export const MicSelectModal: React.FC<MicSelectModalProps> = ({
  onSelectFromDropdown,
  onUseDefaultAndStart,
}) => (
  <div className="hg-backdrop" role="dialog" aria-modal="true" aria-label="Select Microphone">
    <div
      className="hg-confirm-card"
      style={{
        borderColor: 'rgba(34, 229, 208, 0.45)',
        boxShadow: '0 20px 60px rgba(0, 0, 0, 0.7), 0 0 28px rgba(34, 229, 208, 0.18)',
      }}
    >
      <div className="w-12 h-12 rounded-2xl bg-teal-500/15 border border-teal-400/45 text-[#5eead4] flex items-center justify-center mx-auto mb-4 shadow-[0_0_20px_rgba(34,229,208,0.28)]">
        <Mic size={22} />
      </div>
      <h3 className="text-base font-bold text-white mb-2">
        Select Your Microphone
      </h3>
      <p className="text-[13px] text-slate-300 leading-relaxed mb-6">
        You haven&apos;t selected a microphone yet. Please choose your active mic under{' '}
        <strong className="text-[#A7F3D0]">MICROPHONE SOURCE</strong> for the clearest voice pickup — or continue with your default device.
      </p>

      <div className="flex flex-col sm:flex-row items-center justify-center gap-3">
        <button
          type="button"
          onClick={onSelectFromDropdown}
          className="w-full sm:w-auto px-5 py-2.5 rounded-full text-xs font-bold uppercase tracking-wider text-[#A7F3D0] bg-teal-500/15 border border-teal-400/50 hover:bg-teal-500/25 hover:shadow-[0_0_16px_rgba(34,229,208,0.35)] transition-all cursor-pointer"
        >
          Choose Microphone
        </button>
        <button
          type="button"
          onClick={onUseDefaultAndStart}
          className="w-full sm:w-auto inline-flex items-center justify-center gap-1.5 px-5 py-2.5 rounded-full text-xs font-bold uppercase tracking-wider text-[#042f2e] bg-gradient-to-r from-[#22e5d0] to-[#34d399] hover:brightness-110 shadow-[0_0_18px_rgba(34,229,208,0.35)] transition-all cursor-pointer"
        >
          <CheckCircle2 size={14} />
          Use Default &amp; Start
        </button>
      </div>
    </div>
  </div>
)