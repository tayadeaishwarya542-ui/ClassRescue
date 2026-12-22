import React, { useEffect, useState } from 'react';
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  Copy,
  HelpCircle,
  Send,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  XCircle,
} from 'lucide-react';
import { Layout } from '../components/Layout';
import { StatusBadge } from '../components/StatusBadge';
import { TimetableGrid } from '../components/TimetableGrid';
import { useToast } from '../components/Toast';
import { api } from '../lib/api';
import { Disruption, ReschedulingPlan, TimetableEntry } from '../types';
import { formatRelativeDate, formatSlotRange } from '../lib/utils';

const QUICK_EXAMPLES = [
  'Patil sir is on leave after 11',
  'Lab 2 PCs are down today',
  'Room 301 is unavailable from 10 AM',
  'Patil sir is on leave',
  'Lab 1 is unavailable today',
];

export function ReschedulerPage() {
  const { showToast } = useToast();
  const [message, setMessage] = useState('');
  const [analyzing, setAnalyzing] = useState(false);
  const [applying, setApplying] = useState(false);

  const [currentDisruption, setCurrentDisruption] = useState<Disruption | null>(null);
  const [plan, setPlan] = useState<ReschedulingPlan | null>(null);
  const [resources, setResources] = useState<{
    faculty: string[];
    rooms: Array<{ room_number: string; room_type: string }>;
    time_slots: string[];
  } | null>(null);

  // Editable extracted fields for coordinator confirmation / clarification
  const [confirmForm, setConfirmForm] = useState({
    resource_type: 'faculty',
    resource_name: '',
    unavailable_from: '11:00',
    unavailable_until: '',
    reason: '',
  });

  const [generatedNotices, setGeneratedNotices] = useState<
    Array<{ id: number; class_name: string; subject_name: string; notice_text: string; delivery_status: string }>
  >([]);
  const [history, setHistory] = useState<Disruption[]>([]);
  const [todayTimetable, setTodayTimetable] = useState<TimetableEntry[]>([]);

  const loadContext = async () => {
    try {
      const [h, tt] = await Promise.all([
        api.get<Disruption[]>('/api/disruptions'),
        api.get<TimetableEntry[]>('/api/timetable?day_of_week=today'),
      ]);
      setHistory(h);
      setTodayTimetable(tt);
    } catch {
      // silent
    }
  };

  useEffect(() => {
    loadContext();
  }, []);

  const syncConfirmForm = (d: Disruption) => {
    setConfirmForm({
      resource_type: d.resource_type || 'faculty',
      resource_name: d.resource_name || '',
      unavailable_from: d.unavailable_from || '',
      unavailable_until: d.unavailable_until || '',
      reason: d.reason || 'Unexpected disruption',
    });
  };

  const handleAnalyze = async (e?: React.FormEvent, overrideMsg?: string) => {
    if (e) e.preventDefault();
    const text = (overrideMsg ?? message).trim();
    if (!text) return;
    if (overrideMsg) setMessage(overrideMsg);

    setAnalyzing(true);
    setGeneratedNotices([]);
    try {
      const res = await api.post('/api/disruptions/analyze', { message: text, day_of_week: 'today' });
      setCurrentDisruption(res.disruption);
      setPlan(res.plan);
      setResources(res.available_resources);
      syncConfirmForm(res.disruption);
      await loadContext();
      if (res.disruption.status === 'needs_clarification') {
        showToast('More details needed before generating a plan.', 'info');
      } else {
        showToast('Disruption analyzed and checked against clash engine.', 'success');
      }
    } catch (err: any) {
      showToast(err?.message || 'Failed to analyze disruption.', 'error');
    } finally {
      setAnalyzing(false);
    }
  };

  const handleConfirm = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!confirmForm.resource_name || !confirmForm.unavailable_from) {
      showToast('Please select a resource and start time.', 'warning');
      return;
    }
    setAnalyzing(true);
    try {
      const res = await api.post('/api/disruptions/confirm', {
        disruption_id: currentDisruption?.id,
        message: currentDisruption?.raw_message || message,
        ...confirmForm,
        unavailable_until: confirmForm.unavailable_until || null,
        target_date: 'today',
        day_of_week: 'today',
      });
      setCurrentDisruption(res.disruption);
      setPlan(res.plan);
      setResources(res.available_resources);
      syncConfirmForm(res.disruption);
      await loadContext();
      showToast('Plan refreshed with deterministic validation.', 'success');
    } catch (err: any) {
      showToast(err?.message || 'Could not confirm disruption.', 'error');
    } finally {
      setAnalyzing(false);
    }
  };

  const handleApprove = async () => {
    if (!currentDisruption) return;
    setApplying(true);
    try {
      const res = await api.post(`/api/disruptions/${currentDisruption.id}/approve`);
      setCurrentDisruption(res.disruption);
      setGeneratedNotices(res.notices || []);
      setPlan(null);
      await loadContext();
      showToast(res.message, res.unresolved_count > 0 ? 'warning' : 'success');
    } catch (err: any) {
      showToast(err?.message || 'Failed to apply approved timetable.', 'error');
    } finally {
      setApplying(false);
    }
  };

  const handleReject = async () => {
    if (!currentDisruption) return;
    try {
      const res = await api.post(`/api/disruptions/${currentDisruption.id}/reject`);
      showToast(res.message, 'info');
      setCurrentDisruption(null);
      setPlan(null);
      await loadContext();
    } catch (err: any) {
      showToast(err?.message || 'Failed to reject changes.', 'error');
    }
  };

  const copyNotice = async (text: string) => {
    try {
      await navigator.clipboard.writeText(text);
      showToast('Student notice copied to clipboard.', 'success');
    } catch {
      showToast('Could not copy automatically. Please select and copy manually.', 'warning');
    }
  };

  return (
    <Layout
      title="AI Rescheduler"
      subtitle="Report a disruption in everyday language — preview validated fixes before updating the timetable"
    >
      <div className="space-y-6">
        {/* Natural Language Input Card */}
        <div className="rounded-2xl bg-gradient-to-br from-[#0b1120] via-slate-900 to-indigo-950 text-white p-6 shadow-lg">
          <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
            <div className="flex items-center gap-2">
              <Sparkles className="w-5 h-5 text-indigo-300" />
              <h2 className="font-semibold text-base">Describe what went wrong</h2>
            </div>
            <span className="text-[11px] text-indigo-200/90 bg-indigo-500/20 border border-indigo-400/30 rounded-full px-3 py-1 font-medium">
              Always verified by independent clash engine
            </span>
          </div>

          <form onSubmit={(e) => handleAnalyze(e)} className="flex flex-col sm:flex-row gap-3">
            <input
              value={message}
              onChange={(e) => setMessage(e.target.value)}
              placeholder='e.g. "Patil sir is on leave after 11" or "Lab 2 computers are not working today"'
              className="flex-1 rounded-xl bg-white/10 border border-white/20 px-4 py-3 text-sm text-white placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-indigo-400 focus:bg-white/15"
            />
            <button
              type="submit"
              disabled={analyzing || !message.trim()}
              className="inline-flex items-center justify-center gap-2 rounded-xl bg-indigo-500 hover:bg-indigo-400 disabled:opacity-50 px-5 py-3 text-sm font-semibold text-white shadow-sm transition-colors whitespace-nowrap"
            >
              {analyzing ? 'Analyzing...' : 'Analyze Disruption'}
              {!analyzing && <Send className="w-4 h-4" />}
            </button>
          </form>

          <div className="mt-4 flex flex-wrap items-center gap-2">
            <span className="text-[11px] text-slate-400 font-medium mr-1">Try examples:</span>
            {QUICK_EXAMPLES.map((ex) => (
              <button
                key={ex}
                type="button"
                onClick={() => handleAnalyze(undefined, ex)}
                className="text-xs bg-white/10 hover:bg-white/20 border border-white/10 text-slate-200 rounded-full px-3 py-1 transition-colors"
              >
                {ex}
              </button>
            ))}
          </div>
        </div>

        {/* Clarification / Extracted Confirmation Panel */}
        {currentDisruption && (
          <div className="grid lg:grid-cols-12 gap-6">
            <div className="lg:col-span-5 bg-white rounded-2xl border border-slate-200 p-5 space-y-4">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <h3 className="font-semibold text-slate-900">1. Extracted Disruption Details</h3>
                  <p className="text-xs text-slate-500 mt-0.5">
                    Source: <strong className="uppercase">{currentDisruption.parser_source}</strong> · Confirm before applying
                  </p>
                </div>
                <StatusBadge status={currentDisruption.status} />
              </div>

              {currentDisruption.status === 'needs_clarification' && (
                <div className="rounded-xl bg-sky-50 border border-sky-200 p-3.5 flex items-start gap-2.5 text-sm text-sky-900">
                  <HelpCircle className="w-5 h-5 text-sky-600 shrink-0 mt-0.5" />
                  <div>
                    <div className="font-semibold text-xs uppercase tracking-wider text-sky-700 mb-0.5">
                      Clarification Needed (No guessing)
                    </div>
                    <p className="text-xs leading-relaxed">{currentDisruption.clarification_question}</p>
                  </div>
                </div>
              )}

              <form onSubmit={handleConfirm} className="space-y-3 text-sm">
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="block text-[11px] font-semibold text-slate-600 mb-1">Resource Type</label>
                    <select
                      value={confirmForm.resource_type}
                      onChange={(e) => setConfirmForm((f) => ({ ...f, resource_type: e.target.value, resource_name: '' }))}
                      className="w-full rounded-lg border border-slate-300 px-2.5 py-2 text-xs bg-white focus:ring-2 focus:ring-indigo-500 focus:outline-none"
                    >
                      <option value="faculty">Faculty</option>
                      <option value="room">Classroom</option>
                      <option value="lab">Laboratory</option>
                    </select>
                  </div>
                  <div>
                    <label className="block text-[11px] font-semibold text-slate-600 mb-1">Affected Resource</label>
                    {resources ? (
                      <select
                        value={confirmForm.resource_name}
                        onChange={(e) => setConfirmForm((f) => ({ ...f, resource_name: e.target.value }))}
                        className="w-full rounded-lg border border-slate-300 px-2.5 py-2 text-xs bg-white focus:ring-2 focus:ring-indigo-500 focus:outline-none"
                      >
                        <option value="">Select...</option>
                        {confirmForm.resource_type === 'faculty'
                          ? resources.faculty.map((name) => (
                              <option key={name} value={name}>
                                {name}
                              </option>
                            ))
                          : resources.rooms
                              .filter((r) =>
                                confirmForm.resource_type === 'lab' ? r.room_type === 'lab' : r.room_type === 'classroom'
                              )
                              .map((r) => (
                                <option key={r.room_number} value={r.room_number}>
                                  {r.room_number}
                                </option>
                              ))}
                      </select>
                    ) : (
                      <input
                        value={confirmForm.resource_name}
                        onChange={(e) => setConfirmForm((f) => ({ ...f, resource_name: e.target.value }))}
                        className="w-full rounded-lg border border-slate-300 px-2.5 py-2 text-xs focus:ring-2 focus:ring-indigo-500 focus:outline-none"
                      />
                    )}
                  </div>
                </div>

                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="block text-[11px] font-semibold text-slate-600 mb-1">Unavailable From (24h)</label>
                    <input
                      type="time"
                      value={confirmForm.unavailable_from}
                      onChange={(e) => setConfirmForm((f) => ({ ...f, unavailable_from: e.target.value }))}
                      className="w-full rounded-lg border border-slate-300 px-2.5 py-2 text-xs focus:ring-2 focus:ring-indigo-500 focus:outline-none"
                    />
                  </div>
                  <div>
                    <label className="block text-[11px] font-semibold text-slate-600 mb-1">Until (Optional)</label>
                    <input
                      type="time"
                      value={confirmForm.unavailable_until}
                      onChange={(e) => setConfirmForm((f) => ({ ...f, unavailable_until: e.target.value }))}
                      className="w-full rounded-lg border border-slate-300 px-2.5 py-2 text-xs focus:ring-2 focus:ring-indigo-500 focus:outline-none"
                    />
                  </div>
                </div>

                <div>
                  <label className="block text-[11px] font-semibold text-slate-600 mb-1">Reason</label>
                  <input
                    value={confirmForm.reason}
                    onChange={(e) => setConfirmForm((f) => ({ ...f, reason: e.target.value }))}
                    className="w-full rounded-lg border border-slate-300 px-2.5 py-2 text-xs focus:ring-2 focus:ring-indigo-500 focus:outline-none"
                  />
                </div>

                {currentDisruption.status !== 'resolved' && currentDisruption.status !== 'rejected' && (
                  <button
                    type="submit"
                    disabled={analyzing}
                    className="w-full rounded-xl border border-indigo-200 bg-indigo-50 hover:bg-indigo-100 text-indigo-700 font-semibold text-xs py-2.5 transition-colors"
                  >
                    Confirm & Re-run Scheduling Engine
                  </button>
                )}
              </form>

              {/* Raw Structured JSON */}
              <div className="pt-2 border-t border-slate-100">
                <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-400 mb-1.5">
                  Structured JSON Output
                </div>
                <pre className="rounded-xl bg-slate-950 text-emerald-300 text-[11px] p-3 overflow-x-auto leading-relaxed">
                  {JSON.stringify(
                    {
                      resource_type: currentDisruption.resource_type,
                      resource_name: currentDisruption.resource_name,
                      unavailable_from: currentDisruption.unavailable_from,
                      unavailable_until: currentDisruption.unavailable_until,
                      date: currentDisruption.parsed_data?.date || 'today',
                      reason: currentDisruption.reason,
                      affected_periods: currentDisruption.parsed_data?.affected_periods || [],
                    },
                    null,
                    2
                  )}
                </pre>
              </div>
            </div>

            {/* Right: Proposed Solution + Deterministic Checks */}
            <div className="lg:col-span-7 bg-white rounded-2xl border border-slate-200 p-5 space-y-4">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div>
                  <h3 className="font-semibold text-slate-900">2. Validated Rescheduling Proposal</h3>
                  <p className="text-xs text-slate-500 mt-0.5">
                    {plan ? plan.summary : currentDisruption.summary || 'Complete details on the left to generate a plan.'}
                  </p>
                </div>
                {plan && (
                  <span
                    className={`inline-flex items-center gap-1 rounded-full border px-3 py-1 text-xs font-semibold ${
                      plan.schedule_validation.is_valid
                        ? 'bg-emerald-50 border-emerald-200 text-emerald-700'
                        : 'bg-rose-50 border-rose-200 text-rose-700'
                    }`}
                  >
                    {plan.schedule_validation.is_valid ? (
                      <ShieldCheck className="w-3.5 h-3.5" />
                    ) : (
                      <ShieldAlert className="w-3.5 h-3.5" />
                    )}
                    {plan.schedule_validation.is_valid ? 'Full Schedule: 0 Clashes' : `${plan.schedule_validation.clash_count} Clash(es)`}
                  </span>
                )}
              </div>

              {!plan && currentDisruption.status === 'needs_clarification' && (
                <div className="rounded-xl border border-dashed border-slate-300 bg-slate-50 p-10 text-center text-sm text-slate-500">
                  Provide the missing time or resource details on the left and click{' '}
                  <strong>Confirm & Re-run Scheduling Engine</strong>.
                </div>
              )}

              {plan && plan.affected_count === 0 && (
                <div className="rounded-xl bg-emerald-50 border border-emerald-200 p-5 flex items-center gap-3 text-emerald-900">
                  <CheckCircle2 className="w-6 h-6 text-emerald-600 shrink-0" />
                  <div className="text-sm">
                    <div className="font-semibold">No classes are affected</div>
                    <p className="text-xs opacity-90 mt-0.5">{plan.summary}</p>
                  </div>
                </div>
              )}

              {plan && plan.suggestions.length > 0 && (
                <div className="space-y-3">
                  {plan.suggestions.map((sug, idx) => {
                    const prev = sug.previous_state;
                    const prop = sug.proposed_state;
                    const checks = sug.validation_report?.checks;
                    return (
                      <div
                        key={idx}
                        className={`rounded-xl border p-4 space-y-3 ${
                          sug.is_valid ? 'bg-indigo-50/40 border-indigo-200' : 'bg-rose-50/60 border-rose-200'
                        }`}
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div className="flex items-center gap-2">
                            <span className="rounded-lg bg-slate-900 text-white px-2.5 py-1 text-xs font-semibold">
                              {prev.class_name}
                            </span>
                            <span className="font-semibold text-sm text-slate-900">{prev.subject_name}</span>
                            {sug.action_type === 'repair_previous' && (
                              <span className="text-[10px] font-bold uppercase tracking-wider bg-amber-100 text-amber-800 px-2 py-0.5 rounded-full">
                                Repairs Earlier Fix
                              </span>
                            )}
                          </div>
                          <StatusBadge status={sug.is_valid ? 'modified' : 'unresolved'} />
                        </div>

                        {sug.is_valid ? (
                          <div className="flex flex-wrap items-center gap-2 text-xs bg-white rounded-lg border border-slate-200 px-3 py-2">
                            <span className="text-slate-500">
                              {formatSlotRange(prev.start_time, prev.end_time)} · {prev.faculty_name} · {prev.room_number}
                            </span>
                            <ArrowRight className="w-3.5 h-3.5 text-indigo-600 shrink-0" />
                            <span className="font-semibold text-indigo-700">
                              {formatSlotRange(prop.start_time, prop.end_time)} · {prop.faculty_name} · {prop.room_number}
                            </span>
                          </div>
                        ) : (
                          <div className="flex items-center gap-2 text-xs font-semibold text-rose-700 bg-white rounded-lg border border-rose-200 px-3 py-2">
                            <AlertTriangle className="w-4 h-4 shrink-0" />
                            Cannot reschedule automatically without violating a constraint.
                          </div>
                        )}

                        <p className="text-xs text-slate-700 leading-relaxed">{sug.explanation}</p>

                        {checks && (
                          <div className="flex flex-wrap gap-2 pt-1">
                            {[
                              ['Faculty Clash-Free', checks.faculty_clash],
                              ['Class Clash-Free', checks.class_clash],
                              ['Room Clash-Free', checks.room_clash],
                              ['Lab Constraint', checks.lab_constraint],
                            ].map(([label, ok]) => (
                              <span
                                key={String(label)}
                                className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
                                  ok ? 'bg-emerald-100 text-emerald-800' : 'bg-rose-100 text-rose-800'
                                }`}
                              >
                                {ok ? <CheckCircle2 className="w-3 h-3" /> : <XCircle className="w-3 h-3" />}
                                {label}
                              </span>
                            ))}
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>
              )}

              {/* Approve / Reject buttons */}
              {plan && currentDisruption.status === 'pending' && (
                <div className="flex flex-wrap items-center justify-end gap-3 pt-3 border-t border-slate-100">
                  <button
                    onClick={handleReject}
                    className="rounded-xl border border-slate-300 bg-white hover:bg-slate-50 text-slate-700 text-sm font-semibold px-4 py-2.5 transition-colors"
                  >
                    Reject Changes
                  </button>
                  <button
                    onClick={handleApprove}
                    disabled={applying}
                    className="inline-flex items-center gap-2 rounded-xl bg-emerald-600 hover:bg-emerald-700 disabled:opacity-60 text-white text-sm font-semibold px-5 py-2.5 shadow-sm transition-colors"
                  >
                    <CheckCircle2 className="w-4 h-4" />
                    {applying ? 'Applying...' : 'Approve & Apply Timetable'}
                  </button>
                </div>
              )}

              {/* Generated Student Notices immediately after approval */}
              {generatedNotices.length > 0 && (
                <div className="rounded-xl bg-emerald-50 border border-emerald-200 p-4 space-y-3">
                  <div className="flex items-center gap-2 text-emerald-900 font-semibold text-sm">
                    <CheckCircle2 className="w-4 h-4 text-emerald-600" />
                    Timetable Updated! Ready-to-Send Student Notice(s)
                  </div>
                  {generatedNotices.map((n) => (
                    <div key={n.id} className="rounded-lg bg-white border border-emerald-200 p-3 space-y-2">
                      <div className="flex items-center justify-between text-xs">
                        <span className="font-semibold text-slate-800">
                          {n.class_name} · {n.subject_name}
                        </span>
                        <button
                          onClick={() => copyNotice(n.notice_text)}
                          className="inline-flex items-center gap-1 text-indigo-600 hover:text-indigo-700 font-semibold"
                        >
                          <Copy className="w-3.5 h-3.5" /> Copy Notice
                        </button>
                      </div>
                      <p className="text-xs text-slate-700 leading-relaxed">{n.notice_text}</p>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}

        {/* Preview Timetable (when a plan is pending) OR Live Today Timetable */}
        <div className="bg-white rounded-2xl border border-slate-200 p-5">
          <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
            <div>
              <h3 className="font-semibold text-slate-900">
                {plan ? '3. Proposed Timetable Preview (Not Committed Yet)' : 'Current Today’s Timetable (Live from Database)'}
              </h3>
              <p className="text-xs text-slate-500">
                {plan
                  ? 'Modified entries are highlighted in indigo; unresolved entries in rose. Click Approve to persist.'
                  : 'Submitting a second disruption starts automatically from this latest timetable.'}
              </p>
            </div>
            <div className="flex items-center gap-3 text-[11px] font-medium text-slate-600">
              <span className="inline-flex items-center gap-1.5">
                <span className="w-2.5 h-2.5 rounded-full bg-slate-300" /> Original
              </span>
              <span className="inline-flex items-center gap-1.5">
                <span className="w-2.5 h-2.5 rounded-full bg-indigo-500" /> Modified
              </span>
              <span className="inline-flex items-center gap-1.5">
                <span className="w-2.5 h-2.5 rounded-full bg-rose-500" /> Unresolved
              </span>
            </div>
          </div>
          <TimetableGrid
            entries={plan ? plan.preview_timetable : todayTimetable}
            usePreviewStatus={Boolean(plan)}
          />
        </div>

        {/* Recent Disruption Log */}
        <div className="bg-white rounded-2xl border border-slate-200 p-5">
          <h3 className="font-semibold text-slate-900 mb-3">Disruption History</h3>
          {history.length === 0 ? (
            <p className="text-xs text-slate-500 py-4 text-center">No disruptions submitted yet.</p>
          ) : (
            <div className="divide-y divide-slate-100">
              {history.map((d) => (
                <div key={d.id} className="py-3 flex flex-wrap items-start justify-between gap-3">
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-sm font-semibold text-slate-900">“{d.raw_message}”</span>
                      <StatusBadge status={d.status} />
                    </div>
                    <p className="text-xs text-slate-500 mt-1">{d.summary || d.clarification_question || d.reason}</p>
                  </div>
                  <span className="text-xs text-slate-400 whitespace-nowrap">{formatRelativeDate(d.created_at)}</span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </Layout>
  );
}

