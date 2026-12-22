import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  Bell,
  Building2,
  CalendarClock,
  CheckCircle2,
  Clock,
  GraduationCap,
  ShieldCheck,
  Sparkles,
  Users,
} from 'lucide-react';
import { Layout } from '../components/Layout';
import { StatusBadge } from '../components/StatusBadge';
import { api } from '../lib/api';
import { DashboardSummary } from '../types';
import { formatRelativeDate, formatSlotRange, labelForAction } from '../lib/utils';

export function DashboardPage() {
  const [data, setData] = useState<DashboardSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const load = async () => {
    setLoading(true);
    try {
      const res = await api.get<DashboardSummary>('/api/dashboard/summary');
      setData(res);
    } catch (err: any) {
      setError(err?.message || 'Failed to load dashboard.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  return (
    <Layout
      title="Coordinator Dashboard"
      subtitle={data ? `Live schedule overview for ${data.today_day}` : 'Loading college metrics...'}
      actions={
        <Link
          to="/rescheduler"
          className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold px-4 py-2.5 shadow-sm transition-colors"
        >
          <Sparkles className="w-4 h-4" /> Report Disruption
        </Link>
      }
    >
      {error && (
        <div className="mb-6 rounded-xl bg-rose-50 border border-rose-200 p-4 text-sm text-rose-700">{error}</div>
      )}

      {loading && !data ? (
        <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {[...Array(7)].map((_, i) => (
            <div key={i} className="h-28 rounded-2xl bg-white border border-slate-200 animate-pulse" />
          ))}
        </div>
      ) : data ? (
        <div className="space-y-6">
          {/* Health banner */}
          <div
            className={`rounded-2xl border p-4 flex flex-wrap items-center justify-between gap-3 ${
              data.metrics.schedule_is_valid
                ? 'bg-emerald-50/70 border-emerald-200 text-emerald-950'
                : 'bg-rose-50 border-rose-200 text-rose-950'
            }`}
          >
            <div className="flex items-center gap-3">
              {data.metrics.schedule_is_valid ? (
                <ShieldCheck className="w-6 h-6 text-emerald-600 shrink-0" />
              ) : (
                <AlertTriangle className="w-6 h-6 text-rose-600 shrink-0" />
              )}
              <div>
                <div className="font-semibold text-sm">
                  {data.metrics.schedule_is_valid
                    ? 'Deterministic Clash Check: Today’s schedule has 0 conflicts'
                    : `Attention: ${data.metrics.clash_count} schedule clash(es) detected`}
                </div>
                <div className="text-xs opacity-80">
                  Parser mode:{' '}
                  <strong className="uppercase">
                    {data.ai_provider === 'fallback_nlp' ? 'Built-in NLP Parser' : data.ai_provider}
                  </strong>{' '}
                  · SMTP email: <strong>{data.smtp_configured ? 'Connected' : 'Draft / Manual Copy'}</strong>
                </div>
              </div>
            </div>
            <Link
              to="/timetable"
              className="text-xs font-semibold inline-flex items-center gap-1 hover:underline"
            >
              Inspect timetable <ArrowRight className="w-3.5 h-3.5" />
            </Link>
          </div>

          {/* 7 Required Live KPIs */}
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
            <KpiCard icon={Users} label="Faculty Members" value={data.metrics.total_faculty} accent="indigo" to="/faculty" />
            <KpiCard icon={GraduationCap} label="Classes" value={data.metrics.total_classes} accent="sky" to="/classes" />
            <KpiCard
              icon={Building2}
              label="Rooms & Labs"
              value={data.metrics.total_rooms_and_labs}
              sub={`${data.metrics.total_rooms} rooms · ${data.metrics.total_labs} labs`}
              accent="violet"
              to="/rooms"
            />
            <KpiCard
              icon={CalendarClock}
              label="Today’s Lectures"
              value={data.metrics.todays_lectures}
              sub={`${data.metrics.modified_today} modified today`}
              accent="slate"
              to="/timetable"
            />
            <KpiCard
              icon={AlertTriangle}
              label="Active Disruptions"
              value={data.metrics.active_disruptions}
              accent={data.metrics.active_disruptions > 0 ? 'rose' : 'slate'}
              to="/rescheduler"
            />
            <KpiCard
              icon={CheckCircle2}
              label="Resolved Disruptions"
              value={data.metrics.resolved_disruptions}
              accent="emerald"
              to="/rescheduler"
            />
            <KpiCard
              icon={Clock}
              label="Pending Changes"
              value={data.metrics.pending_changes}
              accent={data.metrics.pending_changes > 0 ? 'amber' : 'slate'}
              to="/rescheduler"
            />
            {/* Quick Actions Card */}
            <div className="rounded-2xl bg-gradient-to-br from-[#0b1120] to-indigo-950 text-white p-5 flex flex-col justify-between">
              <div className="text-xs font-semibold uppercase tracking-wider text-indigo-300">Quick Actions</div>
              <div className="flex flex-col gap-1.5 mt-3">
                <Link to="/rescheduler" className="text-xs font-semibold text-white hover:text-indigo-200 flex items-center gap-1.5">
                  <Sparkles className="w-3.5 h-3.5" /> Launch AI Rescheduler
                </Link>
                <Link to="/timetable" className="text-xs font-medium text-slate-300 hover:text-white flex items-center gap-1.5">
                  <CalendarClock className="w-3.5 h-3.5" /> Manage Timetable
                </Link>
                <Link to="/notifications" className="text-xs font-medium text-slate-300 hover:text-white flex items-center gap-1.5">
                  <Bell className="w-3.5 h-3.5" /> View Student Notices
                </Link>
              </div>
            </div>
          </div>

          {/* Main grid */}
          <div className="grid lg:grid-cols-12 gap-6">
            {/* Today's Timetable Preview */}
            <div className="lg:col-span-7 bg-white rounded-2xl border border-slate-200 p-5">
              <div className="flex items-center justify-between mb-4">
                <div>
                  <h2 className="font-semibold text-slate-900">Today’s Timetable Preview</h2>
                  <p className="text-xs text-slate-500">{data.today_day} — live database records</p>
                </div>
                <Link to="/timetable" className="text-xs font-semibold text-indigo-600 hover:text-indigo-700">
                  Full View →
                </Link>
              </div>

              {data.today_timetable.length === 0 ? (
                <p className="text-sm text-slate-500 py-6 text-center">No lectures scheduled for today.</p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-sm">
                    <thead>
                      <tr className="border-b border-slate-100 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                        <th className="py-2.5 pr-3">Time</th>
                        <th className="py-2.5 px-2">Class</th>
                        <th className="py-2.5 px-2">Subject</th>
                        <th className="py-2.5 px-2">Faculty</th>
                        <th className="py-2.5 px-2">Room</th>
                        <th className="py-2.5 pl-2">Status</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {data.today_timetable.map((row) => (
                        <tr
                          key={row.id}
                          className={row.status === 'modified' ? 'bg-indigo-50/40' : row.status === 'unresolved' ? 'bg-rose-50/40' : ''}
                        >
                          <td className="py-3 pr-3 font-medium text-slate-900 whitespace-nowrap">
                            {formatSlotRange(row.start_time, row.end_time)}
                          </td>
                          <td className="py-3 px-2 font-semibold">{row.class_name}</td>
                          <td className="py-3 px-2 text-slate-700">{row.subject_name}</td>
                          <td className="py-3 px-2 text-slate-700">{row.faculty_name}</td>
                          <td className="py-3 px-2 text-slate-700">{row.room_number}</td>
                          <td className="py-3 pl-2">
                            <StatusBadge status={row.status} />
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>

            {/* Disruption History & Notices */}
            <div className="lg:col-span-5 space-y-6">
              <div className="bg-white rounded-2xl border border-slate-200 p-5">
                <div className="flex items-center justify-between mb-3">
                  <h2 className="font-semibold text-slate-900">Disruption History</h2>
                  <Link to="/rescheduler" className="text-xs font-semibold text-indigo-600">
                    Open →
                  </Link>
                </div>
                {data.recent_disruptions.length === 0 ? (
                  <p className="text-xs text-slate-500 py-4 text-center">No disruptions reported yet.</p>
                ) : (
                  <div className="space-y-3">
                    {data.recent_disruptions.map((d) => (
                      <div key={d.id} className="rounded-xl border border-slate-100 bg-slate-50/70 p-3">
                        <div className="flex items-start justify-between gap-2">
                          <div className="text-sm font-medium text-slate-900 line-clamp-1">“{d.raw_message}”</div>
                          <StatusBadge status={d.status} />
                        </div>
                        <div className="text-xs text-slate-500 mt-1 flex items-center justify-between gap-2">
                          <span className="truncate">{d.summary || d.resource_name || 'Awaiting confirmation'}</span>
                          <span className="whitespace-nowrap">{formatRelativeDate(d.created_at)}</span>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              <div className="bg-white rounded-2xl border border-slate-200 p-5">
                <div className="flex items-center justify-between mb-3">
                  <h2 className="font-semibold text-slate-900 flex items-center gap-1.5">
                    <Bell className="w-4 h-4 text-indigo-600" /> Recent Student Notices
                  </h2>
                  <Link to="/notifications" className="text-xs font-semibold text-indigo-600">
                    All →
                  </Link>
                </div>
                {data.recent_notifications.length === 0 ? (
                  <p className="text-xs text-slate-500 py-4 text-center">
                    Notices appear automatically after you approve a schedule change.
                  </p>
                ) : (
                  <div className="space-y-2.5">
                    {data.recent_notifications.map((n) => (
                      <div key={n.id} className="rounded-xl border border-slate-100 p-3 text-xs">
                        <div className="flex items-center justify-between mb-1">
                          <span className="font-semibold text-slate-800">
                            {n.class_name} · {n.subject_name}
                          </span>
                          <StatusBadge status={n.delivery_status} />
                        </div>
                        <p className="text-slate-600 line-clamp-2">{n.notice_text}</p>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          </div>

          {/* Recent Activity */}
          <div className="bg-white rounded-2xl border border-slate-200 p-5">
            <div className="flex items-center justify-between mb-3">
              <h2 className="font-semibold text-slate-900 flex items-center gap-1.5">
                <Activity className="w-4 h-4 text-indigo-600" /> Recent Activity
              </h2>
              <Link to="/history" className="text-xs font-semibold text-indigo-600">
                Full Audit Log →
              </Link>
            </div>
            {data.recent_activity.length === 0 ? (
              <p className="text-xs text-slate-500 py-4 text-center">No activity logged yet.</p>
            ) : (
              <div className="divide-y divide-slate-100">
                {data.recent_activity.map((a) => (
                  <div key={a.id} className="py-2.5 flex flex-wrap items-center justify-between gap-2 text-xs">
                    <div className="flex items-center gap-2.5 min-w-0">
                      <span className="px-2 py-0.5 rounded-md bg-slate-100 font-semibold text-slate-700 whitespace-nowrap">
                        {labelForAction(a.action)}
                      </span>
                      <span className="text-slate-600 truncate">{a.details}</span>
                    </div>
                    <div className="text-slate-400 whitespace-nowrap">
                      {a.user_email} · {formatRelativeDate(a.created_at)}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      ) : null}
    </Layout>
  );
}

function KpiCard({
  icon: Icon,
  label,
  value,
  sub,
  accent,
  to,
}: {
  icon: any;
  label: string;
  value: number;
  sub?: string;
  accent: string;
  to: string;
}) {
  const colors: Record<string, string> = {
    indigo: 'bg-indigo-50 text-indigo-600',
    sky: 'bg-sky-50 text-sky-600',
    violet: 'bg-violet-50 text-violet-600',
    emerald: 'bg-emerald-50 text-emerald-600',
    amber: 'bg-amber-50 text-amber-600',
    rose: 'bg-rose-50 text-rose-600',
    slate: 'bg-slate-100 text-slate-600',
  };
  return (
    <Link
      to={to}
      className="group rounded-2xl bg-white border border-slate-200 hover:border-indigo-200 hover:shadow-sm p-5 transition-all"
    >
      <div className="flex items-center justify-between">
        <span className="text-xs font-semibold text-slate-500">{label}</span>
        <div className={`w-8 h-8 rounded-lg flex items-center justify-center ${colors[accent] || colors.slate}`}>
          <Icon className="w-4 h-4" />
        </div>
      </div>
      <div className="text-3xl font-bold text-slate-900 mt-2 tracking-tight">{value}</div>
      {sub && <div className="text-[11px] text-slate-500 mt-1">{sub}</div>}
    </Link>
  );
}

