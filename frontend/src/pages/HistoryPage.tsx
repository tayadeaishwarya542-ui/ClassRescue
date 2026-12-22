import { useEffect, useState } from 'react';
import { History } from 'lucide-react';
import { Layout } from '../components/Layout';
import { api } from '../lib/api';
import { AuditLogItem } from '../types';
import { formatDateTime, labelForAction } from '../lib/utils';

export function HistoryPage() {
  const [logs, setLogs] = useState<AuditLogItem[]>([]);
  const [filter, setFilter] = useState('all');
  const [loading, setLoading] = useState(true);

  const load = async (f: string) => {
    setLoading(true);
    try {
      const q = f === 'all' ? '' : `?action=${encodeURIComponent(f)}`;
      setLogs(await api.get<AuditLogItem[]>(`/api/audit${q}`));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load(filter);
  }, [filter]);

  return (
    <Layout
      title="Activity History & Audit Logs"
      subtitle="Immutable trail of logins, timetable updates, disruptions, approvals, rejections, and notices"
      actions={
        <select
          value={filter}
          onChange={(e) => setFilter(e.target.value)}
          className="rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-700"
        >
          <option value="all">All Actions</option>
          <option value="login">Auth Events</option>
          <option value="disruption">Disruptions</option>
          <option value="timetable">Timetable Changes</option>
          <option value="notification">Notifications</option>
          <option value="faculty">Faculty</option>
          <option value="room">Rooms & Labs</option>
        </select>
      }
    >
      <div className="bg-white rounded-2xl border border-slate-200 overflow-hidden">
        {loading ? (
          <div className="p-10 text-center text-sm text-slate-500">Loading audit logs...</div>
        ) : logs.length === 0 ? (
          <div className="p-12 text-center">
            <History className="w-8 h-8 text-slate-300 mx-auto mb-2" />
            <p className="text-sm text-slate-500">No matching activity records found.</p>
          </div>
        ) : (
          <div className="divide-y divide-slate-100">
            {logs.map((log) => (
              <div key={log.id} className="p-4 hover:bg-slate-50/70 space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="rounded-md bg-indigo-50 text-indigo-700 border border-indigo-200 px-2 py-0.5 text-[11px] font-semibold">
                      {labelForAction(log.action)}
                    </span>
                    <span className="text-sm font-medium text-slate-900">{log.details}</span>
                  </div>
                  <span className="text-xs text-slate-400 whitespace-nowrap">{formatDateTime(log.created_at)}</span>
                </div>
                <div className="text-xs text-slate-500 flex flex-wrap items-center gap-x-4 gap-y-1">
                  <span>User: <strong>{log.user_email || 'System'}</strong></span>
                  {log.entity_type && <span>Entity: {log.entity_type} #{log.entity_id}</span>}
                  {log.ip_address && <span>IP: {log.ip_address}</span>}
                </div>
                {(log.previous_values || log.updated_values) && (
                  <details className="text-[11px]">
                    <summary className="cursor-pointer text-indigo-600 font-semibold hover:underline">
                      Inspect previous / updated values
                    </summary>
                    <div className="grid md:grid-cols-2 gap-2 mt-2">
                      {log.previous_values && (
                        <pre className="rounded-lg bg-slate-900 text-rose-200 p-2.5 overflow-x-auto">
                          {JSON.stringify(log.previous_values, null, 2)}
                        </pre>
                      )}
                      {log.updated_values && (
                        <pre className="rounded-lg bg-slate-900 text-emerald-200 p-2.5 overflow-x-auto">
                          {JSON.stringify(log.updated_values, null, 2)}
                        </pre>
                      )}
                    </div>
                  </details>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    </Layout>
  );
}

