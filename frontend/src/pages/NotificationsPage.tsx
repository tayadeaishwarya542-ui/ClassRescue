import React, { useEffect, useState } from 'react';
import { Bell, CheckCircle2, Copy, Mail } from 'lucide-react';
import { Layout } from '../components/Layout';
import { Modal } from '../components/Modal';
import { StatusBadge } from '../components/StatusBadge';
import { useToast } from '../components/Toast';
import { api } from '../lib/api';
import { NotificationItem } from '../types';
import { formatDateTime } from '../lib/utils';

export function NotificationsPage() {
  const { showToast } = useToast();
  const [items, setItems] = useState<NotificationItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [emailModal, setEmailModal] = useState<NotificationItem | null>(null);
  const [recipients, setRecipients] = useState('');
  const [sending, setSending] = useState(false);

  const load = async () => {
    setLoading(true);
    try {
      setItems(await api.get<NotificationItem[]>('/api/notifications'));
    } catch (err: any) {
      showToast(err?.message || 'Failed to load notifications.', 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const copyNotice = async (text: string) => {
    try {
      await navigator.clipboard.writeText(text);
      showToast('Student notice copied to clipboard.', 'success');
    } catch {
      showToast('Unable to copy automatically.', 'warning');
    }
  };

  const markSent = async (n: NotificationItem) => {
    try {
      await api.post(`/api/notifications/${n.id}/mark-sent`);
      showToast('Marked as manually shared.', 'success');
      load();
    } catch (err: any) {
      showToast(err?.message || 'Failed to update notice.', 'error');
    }
  };

  const sendEmail = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!emailModal) return;
    const emails = recipients.split(',').map((s) => s.trim()).filter(Boolean);
    if (!emails.length) return;
    setSending(true);
    try {
      const res = await api.post(`/api/notifications/${emailModal.id}/send-email`, {
        recipient_emails: emails,
      });
      showToast(res.message, 'success');
      setEmailModal(null);
      setRecipients('');
      load();
    } catch (err: any) {
      showToast(err?.message || 'Email delivery failed.', 'error');
      load();
    } finally {
      setSending(false);
    }
  };

  return (
    <Layout
      title="Student Notifications"
      subtitle="Short class-group notices generated automatically when timetable changes are approved"
    >
      {loading ? (
        <div className="h-40 rounded-2xl bg-white border border-slate-200 animate-pulse" />
      ) : items.length === 0 ? (
        <div className="bg-white rounded-2xl border border-slate-200 p-12 text-center">
          <Bell className="w-10 h-10 text-slate-300 mx-auto mb-3" />
          <h3 className="font-semibold text-slate-800">No student notices generated yet</h3>
          <p className="text-sm text-slate-500 mt-1">
            Approve a rescheduling plan in the AI Rescheduler to generate notices automatically.
          </p>
        </div>
      ) : (
        <div className="space-y-4">
          {items.map((n) => (
            <div key={n.id} className="bg-white rounded-2xl border border-slate-200 p-5 space-y-3">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="rounded-lg bg-slate-900 text-white px-2.5 py-1 text-xs font-bold">{n.class_name}</span>
                  <span className="font-semibold text-slate-900">{n.subject_name}</span>
                  <StatusBadge status={n.delivery_status} />
                </div>
                <span className="text-xs text-slate-400">{formatDateTime(n.created_at)}</span>
              </div>

              <div className="rounded-xl bg-slate-50 border border-slate-200 p-4 text-sm text-slate-800 leading-relaxed">
                {n.notice_text}
              </div>

              <div className="grid sm:grid-cols-4 gap-2 text-xs text-slate-600">
                <div className="rounded-lg bg-slate-50 px-3 py-2">
                  <div className="text-[10px] uppercase text-slate-400 font-semibold">Time</div>
                  <div className="font-medium text-slate-800">
                    {n.original_time === n.new_time ? n.new_time : `${n.original_time} → ${n.new_time}`}
                  </div>
                </div>
                <div className="rounded-lg bg-slate-50 px-3 py-2">
                  <div className="text-[10px] uppercase text-slate-400 font-semibold">Faculty</div>
                  <div className="font-medium text-slate-800">
                    {n.original_faculty === n.new_faculty ? n.new_faculty : `${n.original_faculty} → ${n.new_faculty}`}
                  </div>
                </div>
                <div className="rounded-lg bg-slate-50 px-3 py-2">
                  <div className="text-[10px] uppercase text-slate-400 font-semibold">Room / Lab</div>
                  <div className="font-medium text-slate-800">
                    {n.original_room === n.new_room ? n.new_room : `${n.original_room} → ${n.new_room}`}
                  </div>
                </div>
                <div className="rounded-lg bg-slate-50 px-3 py-2">
                  <div className="text-[10px] uppercase text-slate-400 font-semibold">Reason</div>
                  <div className="font-medium text-slate-800 truncate">{n.reason || 'Schedule change'}</div>
                </div>
              </div>

              {n.delivery_note && (
                <p className="text-xs text-slate-500 italic">{n.delivery_note}</p>
              )}

              <div className="flex flex-wrap items-center justify-end gap-2 pt-2 border-t border-slate-100">
                <button
                  onClick={() => copyNotice(n.notice_text)}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white hover:bg-slate-50 text-slate-700 text-xs font-semibold px-3.5 py-2"
                >
                  <Copy className="w-3.5 h-3.5" /> Copy Notice
                </button>
                <button
                  onClick={() => {
                    setEmailModal(n);
                    setRecipients('');
                  }}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-indigo-200 bg-indigo-50 hover:bg-indigo-100 text-indigo-700 text-xs font-semibold px-3.5 py-2"
                >
                  <Mail className="w-3.5 h-3.5" /> Send via Email
                </button>
                {n.delivery_status !== 'sent' && (
                  <button
                    onClick={() => markSent(n)}
                    className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold px-3.5 py-2"
                  >
                    <CheckCircle2 className="w-3.5 h-3.5" /> Mark as Sent
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      )}

      <Modal
        open={Boolean(emailModal)}
        onClose={() => setEmailModal(null)}
        title="Send Notice via SMTP Email"
        subtitle="Only marks as sent when the configured SMTP server accepts the message"
        size="sm"
      >
        <form onSubmit={sendEmail} className="space-y-4 text-sm">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Recipient Emails (comma-separated)</label>
            <input
              required
              value={recipients}
              onChange={(e) => setRecipients(e.target.value)}
              placeholder="cr.sya@college.edu.in, sya@college.edu.in"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
            />
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setEmailModal(null)} className="px-4 py-2 rounded-xl border border-slate-300 text-xs font-semibold">
              Cancel
            </button>
            <button type="submit" disabled={sending} className="px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-xs font-semibold text-white">
              {sending ? 'Sending...' : 'Send Email'}
            </button>
          </div>
        </form>
      </Modal>
    </Layout>
  );
}

