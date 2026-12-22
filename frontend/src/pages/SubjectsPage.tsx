import React, { useEffect, useState } from 'react';
import { BookOpen, Pencil, Plus, Trash2 } from 'lucide-react';
import { Layout } from '../components/Layout';
import { Modal } from '../components/Modal';
import { StatusBadge } from '../components/StatusBadge';
import { useToast } from '../components/Toast';
import { api } from '../lib/api';
import { Subject } from '../types';

export function SubjectsPage() {
  const { showToast } = useToast();
  const [items, setItems] = useState<Subject[]>([]);
  const [loading, setLoading] = useState(true);
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<Subject | null>(null);
  const [formError, setFormError] = useState('');
  const [form, setForm] = useState({
    name: '',
    code: '',
    required_expertise: '',
    subject_type: 'theory' as 'theory' | 'practical',
  });

  const load = async () => {
    setLoading(true);
    try {
      setItems(await api.get<Subject[]>('/api/subjects'));
    } catch (err: any) {
      showToast(err?.message || 'Failed to load subjects.', 'error');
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
    setForm({ name: '', code: '', required_expertise: '', subject_type: 'theory' });
    setModalOpen(true);
  };

  const openEdit = (s: Subject) => {
    setEditing(s);
    setFormError('');
    setForm({
      name: s.name,
      code: s.code,
      required_expertise: s.required_expertise || s.name,
      subject_type: s.subject_type,
    });
    setModalOpen(true);
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setFormError('');
    try {
      if (editing) {
        await api.put(`/api/subjects/${editing.id}`, form);
        showToast(`Updated ${form.name}.`, 'success');
      } else {
        await api.post('/api/subjects', form);
        showToast(`Added ${form.name}.`, 'success');
      }
      setModalOpen(false);
      load();
    } catch (err: any) {
      setFormError(err?.message || 'Failed to save subject.');
    }
  };

  const handleDelete = async (s: Subject) => {
    if (!window.confirm(`Delete subject ${s.name}?`)) return;
    try {
      const res = await api.delete(`/api/subjects/${s.id}`);
      showToast(res.message, 'success');
      load();
    } catch (err: any) {
      showToast(err?.message || 'Cannot delete subject.', 'error');
    }
  };

  return (
    <Layout
      title="Subjects Management"
      subtitle="Define theory vs. practical lab subjects and required faculty expertise"
      actions={
        <button onClick={openCreate} className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold px-4 py-2 shadow-sm">
          <Plus className="w-4 h-4" /> Add Subject
        </button>
      }
    >
      <div className="bg-white rounded-2xl border border-slate-200 overflow-hidden">
        {loading ? (
          <div className="p-10 text-center text-sm text-slate-500">Loading subjects...</div>
        ) : items.length === 0 ? (
          <div className="p-10 text-center">
            <BookOpen className="w-8 h-8 text-slate-300 mx-auto mb-2" />
            <p className="text-sm text-slate-500">No subjects added yet.</p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse min-w-[600px]">
              <thead>
                <tr className="bg-slate-50 border-b border-slate-200 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                  <th className="py-3 px-4">Code</th>
                  <th className="py-3 px-4">Subject Name</th>
                  <th className="py-3 px-4">Required Expertise</th>
                  <th className="py-3 px-4">Classification</th>
                  <th className="py-3 px-4 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 text-sm">
                {items.map((s) => (
                  <tr key={s.id} className="hover:bg-slate-50/70">
                    <td className="py-3.5 px-4 font-mono text-xs font-bold text-indigo-700">{s.code}</td>
                    <td className="py-3.5 px-4 font-semibold text-slate-900">{s.name}</td>
                    <td className="py-3.5 px-4 text-slate-600 text-xs">{s.required_expertise || s.name}</td>
                    <td className="py-3.5 px-4">
                      <StatusBadge status={s.subject_type} />
                    </td>
                    <td className="py-3.5 px-4 text-right">
                      <button onClick={() => openEdit(s)} className="p-1.5 rounded-lg text-slate-400 hover:text-indigo-600 hover:bg-indigo-50">
                        <Pencil className="w-4 h-4" />
                      </button>
                      <button onClick={() => handleDelete(s)} className="p-1.5 rounded-lg text-slate-400 hover:text-rose-600 hover:bg-rose-50">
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

      <Modal open={modalOpen} onClose={() => setModalOpen(false)} title={editing ? `Edit Subject — ${editing.code}` : 'Add Subject'}>
        {formError && <div className="mb-3 rounded-xl bg-rose-50 border border-rose-200 p-3 text-xs text-rose-700">{formError}</div>}
        <form onSubmit={handleSave} className="space-y-4 text-sm">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Subject Name</label>
              <input required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="Operating Systems" className="w-full rounded-lg border border-slate-300 px-3 py-2" />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Subject Code</label>
              <input required value={form.code} onChange={(e) => setForm({ ...form, code: e.target.value })} placeholder="CS204" className="w-full rounded-lg border border-slate-300 px-3 py-2 font-mono uppercase" />
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Required Faculty Expertise</label>
              <input value={form.required_expertise} onChange={(e) => setForm({ ...form, required_expertise: e.target.value })} placeholder="Defaults to subject name" className="w-full rounded-lg border border-slate-300 px-3 py-2" />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Classification</label>
              <select value={form.subject_type} onChange={(e) => setForm({ ...form, subject_type: e.target.value as 'theory' | 'practical' })} className="w-full rounded-lg border border-slate-300 px-3 py-2 bg-white">
                <option value="theory">Theory (Classroom preferred)</option>
                <option value="practical">Practical (Laboratory required)</option>
              </select>
            </div>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setModalOpen(false)} className="px-4 py-2 rounded-xl border border-slate-300 text-xs font-semibold">Cancel</button>
            <button type="submit" className="px-5 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-xs font-semibold text-white">Save Subject</button>
          </div>
        </form>
      </Modal>
    </Layout>
  );
}

