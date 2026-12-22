import React, { useEffect, useState } from 'react';
import { Pencil, Plus, Trash2, Users } from 'lucide-react';
import { Layout } from '../components/Layout';
import { Modal } from '../components/Modal';
import { StatusBadge } from '../components/StatusBadge';
import { useToast } from '../components/Toast';
import { api } from '../lib/api';
import { Faculty } from '../types';
import { formatSlotString } from '../lib/utils';

export function FacultyPage() {
  const { showToast } = useToast();
  const [items, setItems] = useState<Faculty[]>([]);
  const [loading, setLoading] = useState(true);
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<Faculty | null>(null);
  const [formError, setFormError] = useState('');
  const [form, setForm] = useState({
    name: '',
    email: '',
    department: 'Computer Engineering',
    subject_expertise: '',
    availability: '',
    notes: '',
    is_active: true,
  });

  const load = async () => {
    setLoading(true);
    try {
      setItems(await api.get<Faculty[]>('/api/faculty'));
    } catch (err: any) {
      showToast(err?.message || 'Failed to load faculty.', 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const openCreate = () => {
    setEditing(null);
    setFormError('');
    setForm({
      name: '',
      email: '',
      department: 'Computer Engineering',
      subject_expertise: '',
      availability: '11:00-12:00',
      notes: '',
      is_active: true,
    });
    setModalOpen(true);
  };

  const openEdit = (f: Faculty) => {
    setEditing(f);
    setFormError('');
    setForm({
      name: f.name,
      email: f.email || '',
      department: f.department,
      subject_expertise: (f.subject_expertise || []).join(', '),
      availability: (f.availability || []).join(', '),
      notes: f.notes || '',
      is_active: f.is_active,
    });
    setModalOpen(true);
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setFormError('');
    const payload = {
      name: form.name.trim(),
      email: form.email.trim() || null,
      department: form.department.trim(),
      subject_expertise: form.subject_expertise.split(',').map((s) => s.trim()).filter(Boolean),
      availability: form.availability.split(',').map((s) => s.trim()).filter(Boolean),
      notes: form.notes.trim() || null,
      is_active: form.is_active,
    };
    try {
      if (editing) {
        await api.put(`/api/faculty/${editing.id}`, payload);
        showToast(`Updated ${payload.name}.`, 'success');
      } else {
        await api.post('/api/faculty', payload);
        showToast(`Added ${payload.name}.`, 'success');
      }
      setModalOpen(false);
      load();
    } catch (err: any) {
      setFormError(err?.message || 'Failed to save faculty.');
    }
  };

  const handleDelete = async (f: Faculty) => {
    if (!window.confirm(`Delete or deactivate faculty member ${f.name}?`)) return;
    try {
      const res = await api.delete(`/api/faculty/${f.id}`);
      showToast(res.message, 'info');
      load();
    } catch (err: any) {
      showToast(err?.message || 'Delete failed.', 'error');
    }
  };

  return (
    <Layout
      title="Faculty Management"
      subtitle="Manage teaching staff, subject expertise, and strict free-period availability"
      actions={
        <button
          onClick={openCreate}
          className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold px-4 py-2 shadow-sm"
        >
          <Plus className="w-4 h-4" /> Add Faculty
        </button>
      }
    >
      <div className="bg-white rounded-2xl border border-slate-200 overflow-hidden">
        {loading ? (
          <div className="p-10 text-center text-sm text-slate-500">Loading faculty...</div>
        ) : items.length === 0 ? (
          <div className="p-10 text-center">
            <Users className="w-8 h-8 text-slate-300 mx-auto mb-2" />
            <p className="text-sm text-slate-500">No faculty members added yet.</p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse min-w-[720px]">
              <thead>
                <tr className="bg-slate-50 border-b border-slate-200 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                  <th className="py-3 px-4">Name</th>
                  <th className="py-3 px-4">Department</th>
                  <th className="py-3 px-4">Subject Expertise</th>
                  <th className="py-3 px-4">Declared Free Periods</th>
                  <th className="py-3 px-4">Assigned</th>
                  <th className="py-3 px-4">Status</th>
                  <th className="py-3 px-4 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 text-sm">
                {items.map((f) => (
                  <tr key={f.id} className="hover:bg-slate-50/70">
                    <td className="py-3.5 px-4">
                      <div className="font-semibold text-slate-900">{f.name}</div>
                      {f.email && <div className="text-xs text-slate-500">{f.email}</div>}
                    </td>
                    <td className="py-3.5 px-4 text-slate-700 text-xs">{f.department}</td>
                    <td className="py-3.5 px-4">
                      <div className="flex flex-wrap gap-1">
                        {f.subject_expertise.length ? (
                          f.subject_expertise.map((s) => (
                            <span key={s} className="rounded-md bg-indigo-50 text-indigo-700 px-2 py-0.5 text-xs font-medium">
                              {s}
                            </span>
                          ))
                        ) : (
                          <span className="text-xs text-slate-400">None listed</span>
                        )}
                      </div>
                    </td>
                    <td className="py-3.5 px-4">
                      <div className="flex flex-wrap gap-1">
                        {f.availability.length ? (
                          f.availability.map((slot) => (
                            <span key={slot} className="rounded-md bg-emerald-50 text-emerald-700 border border-emerald-200 px-2 py-0.5 text-[11px] font-medium">
                              {formatSlotString(slot)}
                            </span>
                          ))
                        ) : (
                          <span className="text-xs text-slate-400">No extra free period</span>
                        )}
                      </div>
                    </td>
                    <td className="py-3.5 px-4 font-semibold text-slate-700">{f.assigned_lectures_count}</td>
                    <td className="py-3.5 px-4">
                      <StatusBadge status={f.is_active ? 'active' : 'inactive'} />
                    </td>
                    <td className="py-3.5 px-4 text-right whitespace-nowrap">
                      <button
                        onClick={() => openEdit(f)}
                        className="p-1.5 rounded-lg text-slate-400 hover:text-indigo-600 hover:bg-indigo-50"
                      >
                        <Pencil className="w-4 h-4" />
                      </button>
                      <button
                        onClick={() => handleDelete(f)}
                        className="p-1.5 rounded-lg text-slate-400 hover:text-rose-600 hover:bg-rose-50"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <Modal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        title={editing ? `Edit Faculty — ${editing.name}` : 'Add Faculty Member'}
        subtitle="Use 24-hour slot ranges separated by commas for free periods (e.g. 10:00-11:00, 11:00-12:00)"
      >
        {formError && <div className="mb-3 rounded-xl bg-rose-50 border border-rose-200 p-3 text-xs text-rose-700">{formError}</div>}
        <form onSubmit={handleSave} className="space-y-4 text-sm">
          <div className="grid sm:grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Full / Short Name</label>
              <input required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" placeholder="Deshmukh" />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Email (Optional)</label>
              <input type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" placeholder="deshmukh@college.edu.in" />
            </div>
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Department</label>
            <input required value={form.department} onChange={(e) => setForm({ ...form, department: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Subject Expertise (comma-separated)</label>
            <input value={form.subject_expertise} onChange={(e) => setForm({ ...form, subject_expertise: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" placeholder="DSA, OS" />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Free Period Availability (comma-separated HH:MM-HH:MM)</label>
            <input value={form.availability} onChange={(e) => setForm({ ...form, availability: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm font-mono" placeholder="11:00-12:00, 12:00-13:00" />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Notes</label>
            <textarea rows={2} value={form.notes} onChange={(e) => setForm({ ...form, notes: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
          </div>
          <label className="inline-flex items-center gap-2 text-xs font-medium text-slate-700">
            <input type="checkbox" checked={form.is_active} onChange={(e) => setForm({ ...form, is_active: e.target.checked })} className="rounded text-indigo-600" />
            Active for scheduling
          </label>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setModalOpen(false)} className="px-4 py-2 rounded-xl border border-slate-300 text-xs font-semibold">Cancel</button>
            <button type="submit" className="px-5 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-xs font-semibold text-white">Save Faculty</button>
          </div>
        </form>
      </Modal>
    </Layout>
  );
}

