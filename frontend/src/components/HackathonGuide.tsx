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
  <div className="hg-backdrop hg-backdrop-full" role="dialog" aria-modal="true" aria-label="Judge README Guide">
    <div className="hg-modal-frame">
      <div className="hg-modal">
        {/* Header */}
        <div className="hg-modal-head">
          <div className="flex items-center gap-3 min-w-0">
            <div className="w-8 h-8 rounded-xl bg-red-500/15 border border-red-400/40 flex items-center justify-center text-red-300 shrink-0">
              <BookOpen size={17} />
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
          {/* Greeting */}
          <div className="hg-hero">
            <h3 className="text-sm font-bold text-white mb-1">
              Hello, NIAT Solvers League Judge! 👋
            </h3>
            <p className="text-[13px] text-slate-200 leading-relaxed">
              Welcome to <strong className="text-[#A7F3D0]">Priya</strong> — a live <strong className="text-white">AI Voice Receptionist</strong> that answers customer calls just like a real front-desk assistant.{' '}
              <strong className="text-amber-300">Note: &ldquo;FitLife Gym&rdquo; is only a sample demo business and not a live client.</strong>{' '}
              By simply changing one setup file, the exact same system can work for any <strong className="text-white">clinic, gym, salon, or local business</strong> in minutes.
            </p>
          </div>

          {/* 5 Simple Steps */}
          <div>
            <div className="hg-section-title">
              <Mic size={14} /> How to Try &amp; Test the System
            </div>
            <div className="hg-steps">
              <div className="hg-step">
                <span className="hg-step-num">1</span>
                <div className="text-[12.5px] text-slate-200 leading-relaxed">
                  <strong className="text-white">Act Like a Real Customer:</strong> Call as someone asking about gym fees, timings, back pain, or{' '}
                  <strong className="text-[#A7F3D0]">booking a free trial</strong>. Click <strong className="text-white">Demo FAQs</strong> (top-left) anytime for ready-made questions to say.
                </div>
              </div>

              <div className="hg-step">
                <span className="hg-step-num">2</span>
                <div className="text-[12.5px] text-slate-200 leading-relaxed">
                  <strong className="text-white">Start the Call:</strong> Pick your mic if needed, then click the round{' '}
                  <strong className="text-[#A7F3D0]">Microphone button</strong> inside <em>Connection Matrix</em> and allow mic permission. Priya will greet you automatically.
                </div>
              </div>

              <div className="hg-step">
                <span className="hg-step-num">3</span>
                <div className="text-[12.5px] text-slate-200 leading-relaxed">
                  <strong className="text-white">Choose Any Language:</strong> Speak in <strong className="text-[#5eead4]">English, Hindi, Telugu, Kannada, Tamil, Marathi, or Bengali</strong> — Priya switches immediately and replies naturally in that language.
                </div>
              </div>

              <div className="hg-step">
                <span className="hg-step-num">4</span>
                <div className="text-[12.5px] text-slate-200 leading-relaxed">
                  <strong className="text-white">Interrupt Anytime:</strong> Try <strong className="text-[#A7F3D0]">speaking while Priya is still talking</strong> — she stops right away and listens to your new question, just like a real person.
                </div>
              </div>

              <div className="hg-step hg-step-wide">
                <span className="hg-step-num">5</span>
                <div className="text-[12.5px] text-slate-200 leading-relaxed">
                  <strong className="text-white">Check the Automatic Summary &amp; History:</strong> Finish your booking (or click Stop). The top-right{' '}
                  <strong className="text-[#5eead4]">INFO</strong> button glows teal — click it to see the extracted <strong className="text-white">Call Summary</strong>. Then click the{' '}
                  <strong className="text-[#5eead4]">Database icon</strong> beside it to browse every saved call in a clean card view.
                </div>
              </div>
            </div>
          </div>

          {/* Core Features */}
          <div>
            <div className="hg-section-title">
              <Sparkles size={14} /> What Makes This System Special
            </div>
            <div className="hg-grid-2">
              <div className="hg-feature-card">
                <div className="text-xs font-bold text-[#5eead4] mb-1">7-Language Live Voice</div>
                <p className="text-[12px] text-slate-300 leading-relaxed">
                  Switch smoothly across <strong className="text-white">7 Indian languages</strong> during a call, with natural local voices and proper scripts.
                </p>
              </div>
              <div className="hg-feature-card">
                <div className="text-xs font-bold text-sky-300 mb-1">Fast Replies (~1.4 Seconds)</div>
                <p className="text-[12px] text-slate-300 leading-relaxed">
                  Priya starts <strong className="text-white">speaking the first sentence</strong> while the next part of her reply is still being prepared, avoiding long awkward pauses.
                </p>
              </div>
              <div className="hg-feature-card">
                <div className="text-xs font-bold text-violet-300 mb-1">Accurate Business Answers</div>
                <p className="text-[12px] text-slate-300 leading-relaxed">
                  Instantly pulls answers directly from the <strong className="text-white">verified business FAQ sheet</strong>, so Priya does not make up wrong prices or timings.
                </p>
              </div>
              <div className="hg-feature-card">
                <div className="text-xs font-bold text-amber-300 mb-1">Smart 10-Digit Phone Capture</div>
                <p className="text-[12px] text-slate-300 leading-relaxed">
                  Understands natural Indian number speech (like <em>&ldquo;double seven six...&rdquo;</em>) and confirms <strong className="text-white">all 10 digits</strong> before saving.
                </p>
              </div>
              <div className="hg-feature-card">
                <div className="text-xs font-bold text-emerald-300 mb-1">Auto Priority &amp; Smooth Call End</div>
                <p className="text-[12px] text-slate-300 leading-relaxed">
                  Tags callers as <strong className="text-white">Urgent, Hot, or Normal</strong>, ends after a 3-second countdown (cancels if you speak), and closes cleanly after 15s of silence.
                </p>
              </div>
              <div className="hg-feature-card">
                <div className="text-xs font-bold text-pink-300 mb-1">Saved Call History Database</div>
                <p className="text-[12px] text-slate-300 leading-relaxed">
                  Stores every call with <strong className="text-white">Call #, Date &amp; Time (IST), Duration, Priority, and Summary</strong> so staff never lose a customer lead.
                </p>
              </div>
            </div>
          </div>

          {/* How It Works Flow */}
          <div>
            <div className="hg-section-title">
              <Cpu size={14} /> How Your Voice Flows Through the System
            </div>
            <div className="hg-pipeline">
              <span className="hg-pipe-node">Your Mic</span>
              <ArrowRight size={14} className="text-slate-500" />
              <span className="hg-pipe-node">FastAPI Live Server</span>
              <ArrowRight size={14} className="text-slate-500" />
              <span className="hg-pipe-node">Speech-to-Text (Deepgram)</span>
              <ArrowRight size={14} className="text-slate-500" />
              <span className="hg-pipe-node">FAQ Lookup + Phone Check</span>
              <ArrowRight size={14} className="text-slate-500" />
              <span className="hg-pipe-node">AI Brain (Groq LLM)</span>
              <ArrowRight size={14} className="text-slate-500" />
              <span className="hg-pipe-node">Voice Reply (Smallest.ai)</span>
              <ArrowRight size={14} className="text-slate-500" />
              <span className="hg-pipe-node">Live UI + SQLite DB</span>
            </div>
            <p className="text-[11.5px] text-slate-400 mt-1.5 flex items-center gap-1.5">
              <Layers size={13} className="text-[#5eead4] shrink-0" />
              <strong className="text-slate-200">Ready for Real Phone Calls:</strong> Also connected to Twilio (<code className="text-slate-300">/voice</code> &amp; <code className="text-slate-300">/tw-media</code>) so real customers can dial a regular phone number and talk to Priya.
            </p>
          </div>

          {/* Sources & Tools */}
          <div>
            <div className="hg-section-title">
              <Wrench size={14} /> Tools &amp; Services Used
            </div>
            <div className="hg-sources-grid">
              <div className="hg-source-item">
                <span className="hg-source-label">UI &amp; Styling</span>
                <span className="hg-source-val">Uiverse.io, Tailwind, Lucide</span>
              </div>
              <div className="hg-source-item">
                <span className="hg-source-label">AI Dev Tools</span>
                <span className="hg-source-val">Gemini, Antigravity, Cursor</span>
              </div>
              <div className="hg-source-item">
                <span className="hg-source-label">Speech-to-Text</span>
                <span className="hg-source-val">Deepgram Nova-3 (Live)</span>
              </div>
              <div className="hg-source-item">
                <span className="hg-source-label">Text-to-Speech</span>
                <span className="hg-source-val">Smallest.ai Lightning Voice</span>
              </div>
              <div className="hg-source-item">
                <span className="hg-source-label">AI Model</span>
                <span className="hg-source-val">Groq (GPT-OSS 20B / 120B)</span>
              </div>
              <div className="hg-source-item">
                <span className="hg-source-label">Backend &amp; Storage</span>
                <span className="hg-source-val">FastAPI, Local FAQ Search, SQLite</span>
              </div>
              <div className="hg-source-item">
                <span className="hg-source-label">Web App</span>
                <span className="hg-source-val">React 18, TypeScript, Vite</span>
              </div>
              <div className="hg-source-item">
                <span className="hg-source-label">Phone Line Support</span>
                <span className="hg-source-val">Twilio Live Audio Streams</span>
              </div>
            </div>

            <div className="hg-disclaimer-box">
              <strong className="text-amber-200">Disclaimer:</strong> Built completely using{' '}
              <strong>free-tier API credits</strong>, <strong>student subscriptions</strong>, and{' '}
              <strong>open-source tools</strong>.
            </div>
          </div>

          {/* Theme — Wildcard */}
          <div>
            <div className="hg-section-title">
              <Sparkles size={14} /> Theme — Wildcard
            </div>
            <div className="p-3.5 rounded-xl bg-slate-900/80 border border-teal-400/25 hg-wildcard-grid text-[12px] text-slate-200 leading-relaxed">
              <div>
                <div className="text-[10.5px] font-bold uppercase tracking-wider text-[#5eead4] mb-1">
                  The Real-World Problem
                </div>
                <p>
                  Local gyms, clinics, and salons run on a single front desk and often <strong className="text-white">miss phone calls during busy hours or evenings</strong>. Callers in India prefer speaking in their own language, and frustrating &ldquo;Press 1 for timings&rdquo; menus make them hang up and call a competitor.
                </p>
              </div>

              <div>
                <div className="text-[10.5px] font-bold uppercase tracking-wider text-sky-300 mb-1">
                  What This Solves
                </div>
                <p>
                  Priya answers <strong className="text-white">24/7 in 7 Indian languages</strong>, shares accurate business details, lets callers <strong className="text-white">interrupt naturally</strong>, verifies 10-digit phone numbers, and saves a clean <strong className="text-white">lead summary</strong> after every call so no customer is lost.
                </p>
              </div>

              <div>
                <div className="text-[10.5px] font-bold uppercase tracking-wider text-violet-300 mb-1">
                  Why It Will Grow
                </div>
                <p>
                  Fast AI voice replies (<strong className="text-white">~1.4s</strong>) are now affordable and natural, matching India&apos;s preference for <strong className="text-white">quick phone calls over web forms</strong>. Setting up a brand-new clinic or studio only takes <strong className="text-white">swapping one info and FAQ file</strong>, making it easy to scale to many businesses.
                </p>
              </div>
            </div>
          </div>

          {/* Finals Closing Pitch */}
          <div className="hg-finals-note">
            <p className="text-[12.5px] text-slate-100 leading-relaxed">
              <strong className="text-white">A Note to the Panel:</strong> There is a lot more engineering working quietly behind the scenes — from fast live voice streaming and instant interruption handling to real phone-call support for clinics and gyms.{' '}
              <strong className="text-[#A7F3D0]">
                I would truly appreciate the chance to advance to the NIAT Solvers League Finals, where I can demonstrate Priya working live on actual phone calls in front of you.
              </strong>{' '}
              Thank you for trying Priya!
            </p>
          </div>
        </div>

        {/* Footer */}
        <div className="hg-modal-foot">
          <div className="hg-foot-meta">
            <span>You can reopen this guide anytime from the top header · Started Nov 15 for the NIAT Solvers League.</span>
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