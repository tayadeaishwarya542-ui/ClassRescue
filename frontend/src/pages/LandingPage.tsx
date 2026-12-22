import { Link } from 'react-router-dom';
import {
  ArrowRight,
  Bell,
  CalendarCheck2,
  CheckCircle2,
  FlaskConical,
  RefreshCw,
  ShieldCheck,
  Sparkles,
} from 'lucide-react';

export function LandingPage() {
  return (
    <div className="min-h-screen bg-white text-slate-900">
      {/* Header */}
      <header className="sticky top-0 z-30 bg-white/90 backdrop-blur border-b border-slate-100">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-indigo-600 to-indigo-800 flex items-center justify-center shadow-md shadow-indigo-200">
              <ShieldCheck className="w-5 h-5 text-white" />
            </div>
            <div>
              <span className="font-bold text-lg tracking-tight text-slate-900">ClassRescue</span>
              <span className="hidden sm:inline-block ml-2 text-[11px] font-semibold uppercase tracking-wider text-indigo-600 bg-indigo-50 px-2 py-0.5 rounded-full">
                AIgnite 2026
              </span>
            </div>
          </div>
          <div className="flex items-center gap-3">
            <Link
              to="/login"
              className="text-sm font-semibold text-slate-700 hover:text-indigo-700 px-3 py-2 transition-colors"
            >
              Sign in
            </Link>
            <Link
              to="/register"
              className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold px-4 py-2.5 shadow-sm transition-colors"
            >
              Get Started <ArrowRight className="w-4 h-4" />
            </Link>
          </div>
        </div>
      </header>

      {/* Hero */}
      <section className="relative overflow-hidden bg-gradient-to-b from-slate-950 via-[#0f172a] to-slate-900 text-white">
        <div className="absolute inset-0 opacity-20 bg-[radial-gradient(#6366f1_1px,transparent_1px)] [background-size:24px_24px]" />
        <div className="relative max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-20 lg:py-28">
          <div className="grid lg:grid-cols-12 gap-12 items-center">
            <div className="lg:col-span-7">
              <div className="inline-flex items-center gap-2 rounded-full bg-indigo-500/15 border border-indigo-400/30 px-3.5 py-1.5 text-xs font-semibold text-indigo-200 mb-6">
                <Sparkles className="w-3.5 h-3.5" />
                AI Disruption Parsing + Deterministic Clash Verification
              </div>
              <h1 className="text-4xl sm:text-5xl lg:text-6xl font-extrabold tracking-tight leading-[1.08]">
                Fix sudden timetable disruptions in{' '}
                <span className="text-transparent bg-clip-text bg-gradient-to-r from-indigo-300 to-sky-300">
                  seconds, not hours.
                </span>
              </h1>
              <p className="mt-6 text-lg text-slate-300 max-w-2xl leading-relaxed">
                Type what went wrong in everyday language—like <em>“Patil sir is on leave after 11”</em> or{' '}
                <em>“Lab 2 PCs are down today.”</em> ClassRescue finds affected classes, calculates clash-free
                replacements, updates the real database schedule, and drafts student notices.
              </p>
              <div className="mt-8 flex flex-wrap items-center gap-3">
                <Link
                  to="/login"
                  className="inline-flex items-center gap-2 rounded-xl bg-indigo-500 hover:bg-indigo-400 text-white font-semibold px-6 py-3.5 shadow-lg shadow-indigo-900/40 transition-all"
                >
                  Open Coordinator Workspace <ArrowRight className="w-4 h-4" />
                </Link>
                <Link
                  to="/register"
                  className="inline-flex items-center gap-2 rounded-xl bg-white/10 hover:bg-white/15 border border-white/15 text-white font-semibold px-6 py-3.5 transition-all"
                >
                  Create College Account
                </Link>
              </div>
              <div className="mt-8 flex flex-wrap items-center gap-x-6 gap-y-2 text-xs text-slate-300">
                <span className="flex items-center gap-1.5">
                  <CheckCircle2 className="w-4 h-4 text-emerald-400" /> Zero faculty, class, or room clashes
                </span>
                <span className="flex items-center gap-1.5">
                  <CheckCircle2 className="w-4 h-4 text-emerald-400" /> Lab-to-lab practical enforcement
                </span>
                <span className="flex items-center gap-1.5">
                  <CheckCircle2 className="w-4 h-4 text-emerald-400" /> Multi-disruption repair & undo
                </span>
              </div>
            </div>

            {/* Live Workflow Preview Card */}
            <div className="lg:col-span-5">
              <div className="rounded-2xl bg-slate-900/90 border border-slate-700/80 shadow-2xl p-6 space-y-4">
                <div className="flex items-center justify-between border-b border-slate-800 pb-3">
                  <span className="text-xs font-semibold uppercase tracking-wider text-indigo-300">
                    Disruption Resolution Preview
                  </span>
                  <span className="text-[11px] bg-emerald-500/20 text-emerald-300 border border-emerald-500/30 rounded-full px-2.5 py-0.5 font-semibold">
                    0 Clashes
                  </span>
                </div>
                <div className="rounded-xl bg-slate-800/80 p-3.5 text-sm text-slate-200 border border-slate-700">
                  “Patil sir is on leave after 11.”
                </div>
                <div className="rounded-xl bg-indigo-500/10 border border-indigo-400/30 p-3.5 space-y-1.5">
                  <div className="text-xs font-semibold text-indigo-200">Affected: SY-B · DSA (11 AM – 12 PM)</div>
                  <div className="text-sm text-white font-semibold">
                    Patil <span className="text-indigo-300 mx-1">→</span> Deshmukh (Room 302)
                  </div>
                  <p className="text-xs text-slate-300">
                    Deshmukh is free 11–1, has DSA expertise, and creates zero faculty, class, or room clashes.
                  </p>
                </div>
                <div className="rounded-xl bg-emerald-500/10 border border-emerald-400/30 p-3.5">
                  <div className="text-[11px] font-semibold uppercase tracking-wider text-emerald-300 mb-1">
                    Generated Student Notice
                  </div>
                  <p className="text-xs text-slate-200 leading-relaxed">
                    Notice: SY-B students, your DSA session today from 11 AM–12 PM has been assigned to Deshmukh.
                    Reason: Faculty leave. Please check the updated timetable.
                  </p>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Capabilities */}
      <section className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-20">
        <div className="max-w-2xl">
          <h2 className="text-3xl font-bold tracking-tight text-slate-900">
            Engineered for real college timetable operations
          </h2>
          <p className="mt-3 text-slate-600">
            Unlike generic chatbots, ClassRescue separates natural-language understanding from a deterministic backend
            scheduling & clash-detection engine backed by a persistent relational database.
          </p>
        </div>

        <div className="mt-12 grid sm:grid-cols-2 lg:grid-cols-4 gap-6">
          {[
            {
              icon: Sparkles,
              title: 'Natural Language Input',
              desc: 'Understands varied phrasing and asks clarifying questions instead of guessing missing times or rooms.',
            },
            {
              icon: FlaskConical,
              title: 'Independent Clash Engine',
              desc: 'Deterministically blocks faculty clashes, class clashes, room overlaps, and labs put in ordinary rooms.',
            },
            {
              icon: RefreshCw,
              title: 'Multi-Disruption Ready',
              desc: 'Handles consecutive disruptions from the latest timetable while preserving prior valid fixes or repairing them.',
            },
            {
              icon: Bell,
              title: 'Ready Student Notices',
              desc: 'Drafts concise notices ready to copy for class groups, with honest SMTP delivery verification.',
            },
          ].map(({ icon: Icon, title, desc }) => (
            <div
              key={title}
              className="rounded-2xl border border-slate-200 bg-white p-6 hover:border-indigo-200 hover:shadow-md transition-all"
            >
              <div className="w-10 h-10 rounded-xl bg-indigo-50 text-indigo-600 flex items-center justify-center mb-4">
                <Icon className="w-5 h-5" />
              </div>
              <h3 className="font-semibold text-slate-900">{title}</h3>
              <p className="text-sm text-slate-600 mt-2 leading-relaxed">{desc}</p>
            </div>
          ))}
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-slate-200 bg-slate-50 py-8">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 flex flex-wrap items-center justify-between gap-4 text-xs text-slate-500">
          <div className="flex items-center gap-2 font-semibold text-slate-700">
            <CalendarCheck2 className="w-4 h-4 text-indigo-600" />
            ClassRescue · Smart Timetable Management System
          </div>
          <div>Built for AIgnite 2026 · ACES, Dept. of Computer Engineering, JSPM’s RSCOE, Pune</div>
        </div>
      </footer>
    </div>
  );
}

