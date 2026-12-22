import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertTriangle,
  Plus,
  ShieldCheck,
  Sparkles,
  Undo2,
} from 'lucide-react';
import { Layout } from '../components/Layout';
import { Modal } from '../components/Modal';
import { TimetableGrid } from '../components/TimetableGrid';
import { useToast } from '../components/Toast';
import { api } from '../lib/api';
import { ClassGroup, Faculty, Room, Subject, TimetableEntry, ValidationCheckReport } from '../types';
import { DAYS_OF_WEEK } from '../lib/utils';

type ViewMode = 'daily' | 'weekly' | 'class' | 'faculty' | 'room';

export function TimetablePage() {
  const { showToast } = useToast();
  const [view, setView] = useState<ViewMode>('daily');
  const [entries, setEntries] = useState<TimetableEntry[]>([]);
  const [validation, setValidation] = useState<ValidationCheckReport | null>(null);
  const [loading, setLoading] = useState(true);

  const [faculty, setFaculty] = useState<Faculty[]>([]);
  const [classes, setClasses] = useState<ClassGroup[]>([]);
  const [rooms, setRooms] = useState<Room[]>([]);
  const [subjects, setSubjects] = useState<Subject[]>([]);

  const [filterId, setFilterId] = useState<string>('all');
  const [selectedDay, setSelectedDay] = useState<string>('today');

  // Create / edit modal
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<TimetableEntry | null>(null);
  const [form, setForm] = useState({
    day_of_week: 'today',
    start_time: '10:00',
    end_time: '11:00',
    class_id: '',
    subject_id: '',
    faculty_id: '',
    room_id: '',
    change_note: '',
  });
  const [formError, setFormError] = useState('');

  const loadAll = async () => {
    setLoading(true);
    try {
      const [fac, cls, rm, sub] = await Promise.all([
        api.get<Faculty[]>('/api/faculty'),
        api.get<ClassGroup[]>('/api/classes'),
        api.get<Room[]>('/api/rooms'),
        api.get<Subject[]>('/api/subjects'),
      ]);
      setFaculty(fac);
      setClasses(cls);
      setRooms(rm);
      setSubjects(sub);

      const dayParam = view === 'weekly' ? 'all' : selectedDay;
      const params = new URLSearchParams({ day_of_week: dayParam });
      if (view === 'class' && filterId !== 'all') params.set('class_id', filterId);
      if (view === 'faculty' && filterId !== 'all') params.set('faculty_id', filterId);
      if (view === 'room' && filterId !== 'all') params.set('room_id', filterId);

      const [tt, val] = await Promise.all([
        api.get<TimetableEntry[]>(`/api/timetable?${params.toString()}`),
        api.get<ValidationCheckReport>(`/api/timetable/validate?day_of_week=${dayParam}`),
      ]);
      setEntries(tt);
      setValidation(val);
    } catch (err: any) {
      showToast(err?.message || 'Failed to load timetable.', 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
  }, [view, selectedDay, filterId]);

  const openCreate = () => {
    setEditing(null);
    setFormError('');
    setForm({
      day_of_week: 'today',
      start_time: '10:00',
      end_time: '11:00',
      class_id: String(classes[0]?.id || ''),
      subject_id: String(subjects[0]?.id || ''),
      faculty_id: String(faculty[0]?.id || ''),
      room_id: String(rooms[0]?.id || ''),
      change_note: '',
    });
    setModalOpen(true);
  };

  const openEdit = (entry: TimetableEntry) => {
    setEditing(entry);
    setFormError('');
    setForm({
      day_of_week: entry.day_of_week,
      start_time: entry.start_time,
      end_time: entry.end_time,
      class_id: String(entry.class_id),
      subject_id: String(entry.subject_id),
      faculty_id: String(entry.faculty_id),
      room_id: String(entry.room_id),
      change_note: entry.change_note || '',
    });
    setModalOpen(true);
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setFormError('');
    const payload = {
      day_of_week: form.day_of_week,
      start_time: form.start_time,
      end_time: form.end_time,
      class_id: Number(form.class_id),
      subject_id: Number(form.subject_id),
      faculty_id: Number(form.faculty_id),
      room_id: Number(form.room_id),
      change_note: form.change_note || undefined,
    };
    try {
      if (editing) {
        await api.put(`/api/timetable/${editing.id}`, payload);
        showToast('Timetable entry updated and validated.', 'success');
      } else {
        await api.post('/api/timetable', payload);
        showToast('New lecture added with zero clashes.', 'success');
      }
      setModalOpen(false);
      loadAll();
    } catch (err: any) {
      setFormError(err?.message || 'Could not save entry.');
    }
  };

  const handleDelete = async (entry: TimetableEntry) => {
    if (!window.confirm(`Delete ${entry.class_name} ${entry.subject_name} (${entry.start_time}–${entry.end_time})?`)) return;
    try {
      await api.delete(`/api/timetable/${entry.id}`);
      showToast('Timetable entry removed.', 'success');
      loadAll();
    } catch (err: any) {
      showToast(err?.message || 'Could not delete entry.', 'error');
    }
  };

  const handleUndo = async () => {
    try {
      const res = await api.post('/api/timetable/undo-latest');
      showToast(res.message, 'success');
      loadAll();
    } catch (err: any) {
      showToast(err?.message || 'Nothing to undo or rollback blocked.', 'warning');
    }
  };

  return (
    <Layout
      title="Timetable Management"
      subtitle="View daily, weekly, class-wise, faculty-wise, and room-wise schedules with real-time clash protection"
      actions={
        <>
          <button
            onClick={handleUndo}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white hover:bg-slate-50 text-slate-700 text-xs sm:text-sm font-semibold px-3.5 py-2 transition-colors"
          >
            <Undo2 className="w-4 h-4" /> Undo Latest
          </button>
          <Link
            to="/rescheduler"
            className="inline-flex items-center gap-1.5 rounded-xl border border-indigo-200 bg-indigo-50 hover:bg-indigo-100 text-indigo-700 text-xs sm:text-sm font-semibold px-3.5 py-2 transition-colors"
          >
            <Sparkles className="w-4 h-4" /> AI Rescheduler
          </Link>
          <button
            onClick={openCreate}
            className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white text-xs sm:text-sm font-semibold px-4 py-2 shadow-sm transition-colors"
          >
            <Plus className="w-4 h-4" /> Add Entry
          </button>
        </>
      }
    >
      <div className="space-y-5">
        {/* View switcher & Clash status */}
        <div className="bg-white rounded-2xl border border-slate-200 p-4 flex flex-wrap items-center justify-between gap-4">
          <div className="flex flex-wrap items-center gap-1.5 bg-slate-100 p-1 rounded-xl">
            {(
              [
                ['daily', 'Daily'],
                ['weekly', 'Weekly'],
                ['class', 'Class-wise'],
                ['faculty', 'Faculty-wise'],
                ['room', 'Room-wise'],
              ] as Array<[ViewMode, string]>
            ).map(([k, label]) => (
              <button
                key={k}
                onClick={() => {
                  setView(k);
                  setFilterId('all');
                }}
                className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-all ${
                  view === k ? 'bg-white text-indigo-700 shadow-sm' : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                {label}
              </button>
            ))}
          </div>

          <div className="flex flex-wrap items-center gap-3">
            {view === 'daily' && (
              <select
                value={selectedDay}
                onChange={(e) => setSelectedDay(e.target.value)}
                className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium bg-white"
              >
                <option value="today">Today</option>
                {DAYS_OF_WEEK.map((d) => (
                  <option key={d} value={d}>
                    {d}
                  </option>
                ))}
              </select>
            )}
            {view === 'class' && (
              <select
                value={filterId}
                onChange={(e) => setFilterId(e.target.value)}
                className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium bg-white"
              >
                <option value="all">All Classes</option>
                {classes.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name}
                  </option>
                ))}
              </select>
            )}
            {view === 'faculty' && (
              <select
                value={filterId}
                onChange={(e) => setFilterId(e.target.value)}
                className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium bg-white"
              >
                <option value="all">All Faculty</option>
                {faculty.map((f) => (
                  <option key={f.id} value={f.id}>
                    {f.name}
                  </option>
                ))}
              </select>
            )}
            {view === 'room' && (
              <select
                value={filterId}
                onChange={(e) => setFilterId(e.target.value)}
                className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium bg-white"
              >
                <option value="all">All Rooms & Labs</option>
                {rooms.map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.room_number} ({r.room_type})
                  </option>
                ))}
              </select>
            )}

            {validation && (
              <span
                className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-semibold ${
                  validation.is_valid
                    ? 'bg-emerald-50 border-emerald-200 text-emerald-700'
                    : 'bg-rose-50 border-rose-200 text-rose-700'
                }`}
              >
                {validation.is_valid ? (
                  <>
                    <ShieldCheck className="w-3.5 h-3.5" /> 0 Clashes
                  </>
                ) : (
                  <>
                    <AlertTriangle className="w-3.5 h-3.5" /> {validation.clash_count} Clash(es)
                  </>
                )}
              </span>
            )}
          </div>
        </div>

        {/* Color Legend */}
        <div className="flex flex-wrap items-center gap-4 text-xs text-slate-600 px-1">
          <span className="inline-flex items-center gap-1.5 font-medium">
            <span className="w-3 h-3 rounded-sm bg-slate-200 border border-slate-300" /> Original Schedule
          </span>
          <span className="inline-flex items-center gap-1.5 font-medium">
            <span className="w-3 h-3 rounded-sm bg-indigo-500" /> Modified Assignment
          </span>
          <span className="inline-flex items-center gap-1.5 font-medium">
            <span className="w-3 h-3 rounded-sm bg-rose-500" /> Unresolved Disruption
          </span>
        </div>

        {/* Entries */}
        {loading ? (
          <div className="h-48 rounded-2xl bg-white border border-slate-200 animate-pulse" />
        ) : (
          <TimetableGrid entries={entries} onEdit={openEdit} onDelete={handleDelete} />
        )}
      </div>

      {/* Add / Edit Modal */}
      <Modal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        title={editing ? 'Edit Timetable Entry' : 'Create Timetable Entry'}
        subtitle="Changes are validated deterministically before saving (faculty, class, room & lab constraints)"
      >
        {formError && (
          <div className="mb-4 rounded-xl bg-rose-50 border border-rose-200 px-4 py-3 text-xs text-rose-700 font-medium">
            {formError}
          </div>
        )}
        <form onSubmit={handleSave} className="space-y-4 text-sm">
          <div className="grid grid-cols-3 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Day</label>
              <select
                value={form.day_of_week}
                onChange={(e) => setForm((f) => ({ ...f, day_of_week: e.target.value }))}
                className="w-full rounded-lg border border-slate-300 px-2.5 py-2 text-xs bg-white"
              >
                <option value="today">Today</option>
                {DAYS_OF_WEEK.map((d) => (
                  <option key={d} value={d}>
                    {d}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Start Time</label>
              <input
                type="time"
                required
                value={form.start_time}
                onChange={(e) => setForm((f) => ({ ...f, start_time: e.target.value }))}
                className="w-full rounded-lg border border-slate-300 px-2.5 py-2 text-xs"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">End Time</label>
              <input
                type="time"
                required
                value={form.end_time}
                onChange={(e) => setForm((f) => ({ ...f, end_time: e.target.value }))}
                className="w-full rounded-lg border border-slate-300 px-2.5 py-2 text-xs"
              />
            </div>
          </div>

          <div className="grid sm:grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Class</label>
              <select
                required
                value={form.class_id}
                onChange={(e) => setForm((f) => ({ ...f, class_id: e.target.value }))}
                className="w-full rounded-lg border border-slate-300 px-2.5 py-2 text-xs bg-white"
              >
                {classes.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name} ({c.student_count} students)
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Subject</label>
              <select
                required
                value={form.subject_id}
                onChange={(e) => setForm((f) => ({ ...f, subject_id: e.target.value }))}
                className="w-full rounded-lg border border-slate-300 px-2.5 py-2 text-xs bg-white"
              >
                {subjects.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name} ({s.subject_type})
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="grid sm:grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Faculty</label>
              <select
                required
                value={form.faculty_id}
                onChange={(e) => setForm((f) => ({ ...f, faculty_id: e.target.value }))}
                className="w-full rounded-lg border border-slate-300 px-2.5 py-2 text-xs bg-white"
              >
                {faculty.map((fac) => (
                  <option key={fac.id} value={fac.id}>
                    {fac.name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Room / Lab</label>
              <select
                required
                value={form.room_id}
                onChange={(e) => setForm((f) => ({ ...f, room_id: e.target.value }))}
                className="w-full rounded-lg border border-slate-300 px-2.5 py-2 text-xs bg-white"
              >
                {rooms.map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.room_number} ({r.room_type})
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Change Note (Optional)</label>
            <input
              value={form.change_note}
              onChange={(e) => setForm((f) => ({ ...f, change_note: e.target.value }))}
              placeholder="Reason for manual adjustment"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
            />
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={() => setModalOpen(false)}
              className="px-4 py-2 rounded-xl border border-slate-300 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              Cancel
            </button>
            <button
              type="submit"
              className="px-5 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-xs font-semibold text-white"
            >
              {editing ? 'Save & Validate' : 'Create Entry'}
            </button>
          </div>
        </form>
      </Modal>
    </Layout>
  );
}

