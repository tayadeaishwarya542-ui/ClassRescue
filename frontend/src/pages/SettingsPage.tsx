import React, { useEffect, useState } from 'react';
import { Database, RefreshCw, Save, ShieldCheck, Sparkles } from 'lucide-react';
import { Layout } from '../components/Layout';
import { useToast } from '../components/Toast';
import { useAuth } from '../context/AuthContext';
import { api } from '../lib/api';

export function SettingsPage() {
  const { showToast } = useToast();
  const { refreshUser } = useAuth();
  const [system, setSystem] = useState<any>(null);
  const [form, setForm] = useState({
    name: '',
    department: '',
    city: '',
    time_slots: '',
    working_days: '',
  });
  const [saving, setSaving] = useState(false);
  const [resetting, setResetting] = useState(false);

  const load = async () => {
    try {
      const res = await api.get('/api/settings');
      setSystem(res.system);
      setForm({
        name: res.college.name,
        department: res.college.department,
        city: res.college.city,
        time_slots: (res.college.time_slots || []).join(', '),
        working_days: (res.college.working_days || []).join(', '),
      });
    } catch (err: any) {
      showToast(err?.message || 'Failed to load settings.', 'error');
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      await api.put('/api/settings/college', {
        name: form.name,
        department: form.department,
        city: form.city,
        time_slots: form.time_slots.split(',').map((s) => s.trim()).filter(Boolean),
        working_days: form.working_days.split(',').map((s) => s.trim()).filter(Boolean),
      });
      await refreshUser();
      showToast('College settings saved.', 'success');
    } catch (err: any) {
      showToast(err?.message || 'Failed to save settings.', 'error');
    } finally {
      setSaving(false);
    }
  };

  const handleReset = async () => {
    if (!window.confirm('Reset this college’s timetable, disruptions, and resources back to the original AIgnite 2026 baseline dataset?')) return;
    setResetting(true);
    try {
      const res = await api.post('/api/settings/reset-demo-data');
      showToast(res.message, 'success');
    } catch (err: any) {
      showToast(err?.message || 'Failed to reset dataset.', 'error');
    } finally {
      setResetting(false);
    }
  };

  return (
    <Layout title="Settings" subtitle="College configuration, AI parser status, database engine, and demo baseline reset">
      <div className="grid lg:grid-cols-12 gap-6 max-w-5xl">
        <div className="lg:col-span-7 bg-white rounded-2xl border border-slate-200 p-6">
          <h2 className="font-semibold text-slate-900 mb-4">College Timetable Settings</h2>
          <form onSubmit={handleSave} className="space-y-4 text-sm">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">College Name</label>
              <input required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5" />
            </div>
            <div className="grid sm:grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Department</label>
                <input required value={form.department} onChange={(e) => setForm({ ...form, department: e.target.value })} className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5" />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">City</label>
                <input value={form.city} onChange={(e) => setForm({ ...form, city: e.target.value })} className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5" />
              </div>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Daily Time Slots (comma-separated HH:MM-HH:MM)</label>
              <input value={form.time_slots} onChange={(e) => setForm({ ...form, time_slots: e.target.value })} className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 font-mono text-xs" />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Working Days</label>
              <input value={form.working_days} onChange={(e) => setForm({ ...form, working_days: e.target.value })} className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-xs" />
            </div>
            <button type="submit" disabled={saving} className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-semibold px-5 py-2.5">
              <Save className="w-4 h-4" /> {saving ? 'Saving...' : 'Save Settings'}
            </button>
          </form>
        </div>

        <div className="lg:col-span-5 space-y-6">
          <div className="bg-white rounded-2xl border border-slate-200 p-6 space-y-3 text-sm">
            <h2 className="font-semibold text-slate-900">System Diagnostics</h2>
            <div className="flex items-center justify-between py-2 border-b border-slate-100 text-xs">
              <span className="flex items-center gap-2 text-slate-600"><Sparkles className="w-4 h-4 text-indigo-600" /> AI Parser Mode</span>
              <span className="font-semibold uppercase text-slate-900">{system?.ai_provider || 'loading'}</span>
            </div>
            <div className="flex items-center justify-between py-2 border-b border-slate-100 text-xs">
              <span className="flex items-center gap-2 text-slate-600"><Database className="w-4 h-4 text-indigo-600" /> Database Engine</span>
              <span className="font-semibold uppercase text-slate-900">{system?.database_engine || 'loading'}</span>
            </div>
            <div className="flex items-center justify-between py-2 border-b border-slate-100 text-xs">
              <span className="flex items-center gap-2 text-slate-600"><ShieldCheck className="w-4 h-4 text-emerald-600" /> Clash Engine</span>
              <span className="font-semibold text-emerald-700">Deterministic Active</span>
            </div>
            <div className="flex items-center justify-between py-2 text-xs">
              <span className="text-slate-600">SMTP Email Delivery</span>
              <span className={`font-semibold ${system?.smtp_configured ? 'text-emerald-700' : 'text-amber-700'}`}>
                {system?.smtp_configured ? 'Configured' : 'Not Configured'}
              </span>
            </div>
          </div>

          <div className="bg-amber-50 rounded-2xl border border-amber-200 p-6 space-y-3">
            <h3 className="font-semibold text-amber-900 text-sm">Reset to AIgnite 2026 Baseline</h3>
            <p className="text-xs text-amber-800 leading-relaxed">
              Restore this college’s timetable, disruptions, notices, and free-period availability back to the exact
              problem statement dataset for fresh demonstrations.
            </p>
            <button
              onClick={handleReset}
              disabled={resetting}
              className="inline-flex items-center gap-2 rounded-xl bg-amber-600 hover:bg-amber-700 text-white text-xs font-semibold px-4 py-2.5"
            >
              <RefreshCw className={`w-4 h-4 ${resetting ? 'animate-spin' : ''}`} />
              {resetting ? 'Resetting...' : 'Reset Demo Dataset'}
            </button>
          </div>
        </div>
      </div>
    </Layout>
  );
}

