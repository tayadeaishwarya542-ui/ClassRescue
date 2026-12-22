import React, { useEffect, useState } from 'react';
import { Building2, FlaskConical, Pencil, Plus, Trash2 } from 'lucide-react';
import { Layout } from '../components/Layout';
import { Modal } from '../components/Modal';
import { StatusBadge } from '../components/StatusBadge';
import { useToast } from '../components/Toast';
import { api } from '../lib/api';
import { Room } from '../types';
import { formatSlotString } from '../lib/utils';

export function RoomsPage() {
  const { showToast } = useToast();
  const [items, setItems] = useState<Room[]>([]);
  const [loading, setLoading] = useState(true);
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<Room | null>(null);
  const [formError, setFormError] = useState('');
  const [form, setForm] = useState({
    room_number: '',
    room_type: 'classroom' as 'classroom' | 'lab',
    capacity: 65,
    availability: '',
    equipment: '',
    is_active: true,
  });

  const load = async () => {
    setLoading(true);
    try {
      setItems(await api.get<Room[]>('/api/rooms'));
    } catch (err: any) {
      showToast(err?.message || 'Failed to load rooms.', 'error');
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
    setForm({ room_number: '', room_type: 'classroom', capacity: 65, availability: '10:00-11:00', equipment: 'Projector, Whiteboard', is_active: true });
    setModalOpen(true);
  };

  const openEdit = (r: Room) => {
    setEditing(r);
    setFormError('');
    setForm({
      room_number: r.room_number,
      room_type: r.room_type,
      capacity: r.capacity,
      availability: (r.availability || []).join(', '),
      equipment: (r.equipment || []).join(', '),
      is_active: r.is_active,
    });
    setModalOpen(true);
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setFormError('');
    const payload = {
      room_number: form.room_number.trim(),
      room_type: form.room_type,
      capacity: Number(form.capacity),
      availability: form.availability.split(',').map((s) => s.trim()).filter(Boolean),
      equipment: form.equipment.split(',').map((s) => s.trim()).filter(Boolean),
      is_active: form.is_active,
    };
    try {
      if (editing) {
        await api.put(`/api/rooms/${editing.id}`, payload);
        showToast(`Updated ${payload.room_number}.`, 'success');
      } else {
        await api.post('/api/rooms', payload);
        showToast(`Added ${payload.room_number}.`, 'success');
      }
      setModalOpen(false);
      load();
    } catch (err: any) {
      setFormError(err?.message || 'Failed to save room.');
    }
  };

  const handleDelete = async (r: Room) => {
    if (!window.confirm(`Delete ${r.room_number}?`)) return;
    try {
      const res = await api.delete(`/api/rooms/${r.id}`);
      showToast(res.message, 'success');
      load();
    } catch (err: any) {
      showToast(err?.message || 'Cannot delete room.', 'error');
    }
  };

  return (
    <Layout
      title="Rooms & Laboratories"
      subtitle="Configure room types, capacities, equipment, and exact free periods for lab-safe rescheduling"
      actions={
        <button onClick={openCreate} className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold px-4 py-2 shadow-sm">
          <Plus className="w-4 h-4" /> Add Room / Lab
        </button>
      }
    >
      {loading ? (
        <div className="h-40 rounded-2xl bg-white border border-slate-200 animate-pulse" />
      ) : (
        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {items.map((r) => (
            <div key={r.id} className="bg-white rounded-2xl border border-slate-200 p-5 space-y-3 hover:border-indigo-200 transition-all">
              <div className="flex items-start justify-between">
                <div className="flex items-center gap-2.5">
                  <div className={`w-9 h-9 rounded-xl flex items-center justify-center ${r.room_type === 'lab' ? 'bg-violet-50 text-violet-600' : 'bg-slate-100 text-slate-600'}`}>
                    {r.room_type === 'lab' ? <FlaskConical className="w-4 h-4" /> : <Building2 className="w-4 h-4" />}
                  </div>
                  <div>
                    <div className="font-bold text-slate-900">{r.room_number}</div>
                    <div className="text-xs text-slate-500">Capacity: {r.capacity}</div>
                  </div>
                </div>
                <div className="flex gap-1">
                  <button onClick={() => openEdit(r)} className="p-1.5 rounded-lg text-slate-400 hover:text-indigo-600 hover:bg-indigo-50">
                    <Pencil className="w-4 h-4" />
                  </button>
                  <button onClick={() => handleDelete(r)} className="p-1.5 rounded-lg text-slate-400 hover:text-rose-600 hover:bg-rose-50">
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
              </div>

              <div className="flex items-center gap-2">
                <StatusBadge status={r.room_type} />
                <StatusBadge status={r.is_active ? 'active' : 'inactive'} />
                <span className="text-[11px] text-slate-500 ml-auto">{r.assigned_lectures_count} assigned</span>
              </div>

              <div className="pt-2 border-t border-slate-100 space-y-2 text-xs">
                <div>
                  <div className="text-[10px] font-semibold uppercase tracking-wider text-slate-400 mb-1">Free Periods</div>
                  <div className="flex flex-wrap gap-1">
                    {r.availability.length ? (
                      r.availability.map((s) => (
                        <span key={s} className="rounded bg-emerald-50 text-emerald-700 border border-emerald-200 px-2 py-0.5 text-[11px] font-medium">
                          {formatSlotString(s)}
                        </span>
                      ))
                    ) : (
                      <span className="text-slate-400">None listed</span>
                    )}
                  </div>
                </div>
                <div>
                  <div className="text-[10px] font-semibold uppercase tracking-wider text-slate-400 mb-1">Equipment</div>
                  <div className="flex flex-wrap gap-1">
                    {r.equipment.length ? (
                      r.equipment.map((eq) => (
                        <span key={eq} className="rounded bg-slate-100 text-slate-600 px-2 py-0.5 text-[11px]">
                          {eq}
                        </span>
                      ))
                    ) : (
                      <span className="text-slate-400">Standard setup</span>
                    )}
                  </div>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}

      <Modal open={modalOpen} onClose={() => setModalOpen(false)} title={editing ? `Edit ${editing.room_number}` : 'Add Room or Laboratory'}>
        {formError && <div className="mb-3 rounded-xl bg-rose-50 border border-rose-200 p-3 text-xs text-rose-700">{formError}</div>}
        <form onSubmit={handleSave} className="space-y-4 text-sm">
          <div className="grid grid-cols-3 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Room Number</label>
              <input required value={form.room_number} onChange={(e) => setForm({ ...form, room_number: e.target.value })} placeholder="304 / Lab 3" className="w-full rounded-lg border border-slate-300 px-3 py-2" />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Type</label>
              <select value={form.room_type} onChange={(e) => setForm({ ...form, room_type: e.target.value as 'classroom' | 'lab' })} className="w-full rounded-lg border border-slate-300 px-3 py-2 bg-white">
                <option value="classroom">Classroom</option>
                <option value="lab">Laboratory</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Capacity</label>
              <input type="number" min={1} max={1000} required value={form.capacity} onChange={(e) => setForm({ ...form, capacity: Number(e.target.value) })} className="w-full rounded-lg border border-slate-300 px-3 py-2" />
            </div>
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Free Periods (comma-separated HH:MM-HH:MM)</label>
            <input value={form.availability} onChange={(e) => setForm({ ...form, availability: e.target.value })} placeholder="10:00-11:00, 12:00-13:00" className="w-full rounded-lg border border-slate-300 px-3 py-2 font-mono text-xs" />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Equipment (comma-separated)</label>
            <input value={form.equipment} onChange={(e) => setForm({ ...form, equipment: e.target.value })} placeholder="35 PCs, Projector, LAN" className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs" />
          </div>
          <label className="inline-flex items-center gap-2 text-xs font-medium text-slate-700">
            <input type="checkbox" checked={form.is_active} onChange={(e) => setForm({ ...form, is_active: e.target.checked })} className="rounded text-indigo-600" />
            Available for scheduling
          </label>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setModalOpen(false)} className="px-4 py-2 rounded-xl border border-slate-300 text-xs font-semibold">Cancel</button>
            <button type="submit" className="px-5 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-xs font-semibold text-white">Save Room</button>
          </div>
        </form>
      </Modal>
    </Layout>
  );
}

