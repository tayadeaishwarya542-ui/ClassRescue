import React, { useEffect, useState } from 'react';
import { GraduationCap, Pencil, Plus, Trash2 } from 'lucide-react';
import { Layout } from '../components/Layout';
import { Modal } from '../components/Modal';
import { useToast } from '../components/Toast';
import { api } from '../lib/api';
import { ClassGroup } from '../types';

export function ClassesPage() {
  const { showToast } = useToast();
  const [items, setItems] = useState<ClassGroup[]>([]);
  const [loading, setLoading] = useState(true);
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<ClassGroup | null>(null);
  const [formError, setFormError] = useState('');
  const [form, setForm] = useState({
    name: '',
    year: 'SY',
    division: 'A',
    department: 'Computer Engineering',
    student_count: 60,
    group_info: '',
  });

  const load = async () => {
    setLoading(true);
    try {
      setItems(await api.get<ClassGroup[]>('/api/classes'));
    } catch (err: any) {
      showToast(err?.message || 'Failed to load classes.', 'error');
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
    setForm({ name: '', year: 'SY', division: 'A', department: 'Computer Engineering', student_count: 60, group_info: '' });
    setModalOpen(true);
  };

  const openEdit = (c: ClassGroup) => {
    setEditing(c);
    setFormError('');
    setForm({
      name: c.name,
      year: c.year,
      division: c.division,
      department: c.department,
      student_count: c.student_count,
      group_info: c.group_info || '',
    });
    setModalOpen(true);
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setFormError('');
    try {
      const payload = { ...form, student_count: Number(form.student_count) };
      if (editing) {
        await api.put(`/api/classes/${editing.id}`, payload);
        showToast(`Updated class ${form.name}.`, 'success');
      } else {
        await api.post('/api/classes', payload);
        showToast(`Added class ${form.name}.`, 'success');
      }
      setModalOpen(false);
      load();
    } catch (err: any) {
      setFormError(err?.message || 'Failed to save class.');
    }
  };

  const handleDelete = async (c: ClassGroup) => {
    if (!window.confirm(`Delete class ${c.name}?`)) return;
    try {
      const res = await api.delete(`/api/classes/${c.id}`);
      showToast(res.message, 'success');
      load();
    } catch (err: any) {
      showToast(err?.message || 'Cannot delete class.', 'error');
    }
  };

  return (
    <Layout
      title="Classes Management"
      subtitle="Manage academic years, divisions, departments, and student batch sizes"
      actions={
        <button onClick={openCreate} className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold px-4 py-2 shadow-sm">
          <Plus className="w-4 h-4" /> Add Class
        </button>
      }
    >
      {loading ? (
        <div className="h-40 rounded-2xl bg-white border border-slate-200 animate-pulse" />
      ) : items.length === 0 ? (
        <div className="bg-white rounded-2xl border border-slate-200 p-10 text-center">
          <GraduationCap className="w-8 h-8 text-slate-300 mx-auto mb-2" />
          <p className="text-sm text-slate-500">No classes configured yet.</p>
        </div>
      ) : (
        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {items.map((c) => (
            <div key={c.id} className="bg-white rounded-2xl border border-slate-200 p-5 flex flex-col justify-between gap-4 hover:border-indigo-200 transition-all">
              <div>
                <div className="flex items-start justify-between">
                  <div>
                    <span className="inline-block rounded-lg bg-slate-900 text-white px-2.5 py-1 text-sm font-bold">{c.name}</span>
                    <div className="text-xs text-slate-500 mt-2">{c.department}</div>
                  </div>
                  <div className="flex gap-1">
                    <button onClick={() => openEdit(c)} className="p-1.5 rounded-lg text-slate-400 hover:text-indigo-600 hover:bg-indigo-50">
                      <Pencil className="w-4 h-4" />
                    </button>
                    <button onClick={() => handleDelete(c)} className="p-1.5 rounded-lg text-slate-400 hover:text-rose-600 hover:bg-rose-50">
                      <Trash2 className="w-4 h-4" />
                    </button>
                  </div>
                </div>
                {c.group_info && <p className="text-xs text-slate-600 mt-2">{c.group_info}</p>}
              </div>
              <div className="grid grid-cols-3 gap-2 pt-3 border-t border-slate-100 text-center text-xs">
                <div className="rounded-lg bg-slate-50 py-2">
                  <div className="text-slate-400 text-[10px] uppercase font-semibold">Year / Div</div>
                  <div className="font-bold text-slate-800">{c.year}-{c.division}</div>
                </div>
                <div className="rounded-lg bg-slate-50 py-2">
                  <div className="text-slate-400 text-[10px] uppercase font-semibold">Students</div>
                  <div className="font-bold text-slate-800">{c.student_count}</div>
                </div>
                <div className="rounded-lg bg-indigo-50 py-2">
                  <div className="text-indigo-400 text-[10px] uppercase font-semibold">Lectures</div>
                  <div className="font-bold text-indigo-700">{c.assigned_lectures_count}</div>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}

      <Modal open={modalOpen} onClose={() => setModalOpen(false)} title={editing ? `Edit Class — ${editing.name}` : 'Add Class'}>
        {formError && <div className="mb-3 rounded-xl bg-rose-50 border border-rose-200 p-3 text-xs text-rose-700">{formError}</div>}
        <form onSubmit={handleSave} className="space-y-4 text-sm">
          <div className="grid grid-cols-3 gap-3">
            <div className="col-span-1">
              <label className="block text-xs font-semibold text-slate-700 mb-1">Class Name</label>
              <input required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="TY-A" className="w-full rounded-lg border border-slate-300 px-3 py-2" />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Year</label>
              <input required value={form.year} onChange={(e) => setForm({ ...form, year: e.target.value })} placeholder="SY" className="w-full rounded-lg border border-slate-300 px-3 py-2" />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Division</label>
              <input required value={form.division} onChange={(e) => setForm({ ...form, division: e.target.value })} placeholder="A" className="w-full rounded-lg border border-slate-300 px-3 py-2" />
            </div>
          </div>
          <div className="grid sm:grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Department</label>
              <input required value={form.department} onChange={(e) => setForm({ ...form, department: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-2" />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Student Count</label>
              <input type="number" min={1} max={500} required value={form.student_count} onChange={(e) => setForm({ ...form, student_count: Number(e.target.value) })} className="w-full rounded-lg border border-slate-300 px-3 py-2" />
            </div>
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Student Group Info</label>
            <input value={form.group_info} onChange={(e) => setForm({ ...form, group_info: e.target.value })} placeholder="e.g. Second Year Division A" className="w-full rounded-lg border border-slate-300 px-3 py-2" />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setModalOpen(false)} className="px-4 py-2 rounded-xl border border-slate-300 text-xs font-semibold">Cancel</button>
            <button type="submit" className="px-5 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-xs font-semibold text-white">Save Class</button>
          </div>
        </form>
      </Modal>
    </Layout>
  );
}

