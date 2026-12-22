import { Clock, FlaskConical, MapPin, Pencil, Trash2, User } from 'lucide-react';
import { TimetableEntry } from '../types';
import { cn, formatSlotRange } from '../lib/utils';
import { StatusBadge } from './StatusBadge';

interface TimetableGridProps {
  entries: TimetableEntry[];
  onEdit?: (entry: TimetableEntry) => void;
  onDelete?: (entry: TimetableEntry) => void;
  usePreviewStatus?: boolean;
  emptyMessage?: string;
}

export function TimetableGrid({
  entries,
  onEdit,
  onDelete,
  usePreviewStatus = false,
  emptyMessage = 'No lectures scheduled for this view.',
}: TimetableGridProps) {
  if (!entries.length) {
    return (
      <div className="rounded-xl border border-dashed border-slate-300 bg-slate-50/70 p-10 text-center">
        <Clock className="w-8 h-8 text-slate-300 mx-auto mb-2" />
        <p className="text-sm font-medium text-slate-600">{emptyMessage}</p>
      </div>
    );
  }

  return (
    <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">
      <table className="w-full text-left border-collapse min-w-[680px]">
        <thead>
          <tr className="border-b border-slate-200 bg-slate-50/90 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
            <th className="py-3 px-4">Time Slot</th>
            <th className="py-3 px-4">Class</th>
            <th className="py-3 px-4">Subject</th>
            <th className="py-3 px-4">Faculty</th>
            <th className="py-3 px-4">Room / Lab</th>
            <th className="py-3 px-4">Status</th>
            {(onEdit || onDelete) && <th className="py-3 px-4 text-right">Actions</th>}
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100 text-sm">
          {entries.map((entry) => {
            const st = usePreviewStatus ? entry.preview_status || entry.status : entry.status;
            const isModified = st === 'modified';
            const isUnresolved = st === 'unresolved';
            const isLab = entry.subject_type === 'practical' || entry.room_type === 'lab';
            const orig = entry.original_snapshot;

            return (
              <tr
                key={entry.id}
                className={cn(
                  'transition-colors hover:bg-slate-50/80',
                  isModified && 'bg-indigo-50/40 border-l-4 border-l-indigo-500',
                  isUnresolved && 'bg-rose-50/50 border-l-4 border-l-rose-500'
                )}
              >
                <td className="py-3.5 px-4 whitespace-nowrap">
                  <div className="flex items-center gap-1.5 font-semibold text-slate-900">
                    <Clock className="w-3.5 h-3.5 text-slate-400" />
                    {formatSlotRange(entry.start_time, entry.end_time)}
                  </div>
                  {orig && (orig.start_time !== entry.start_time || orig.end_time !== entry.end_time) && (
                    <div className="text-[11px] text-slate-400 line-through mt-0.5 pl-5">
                      {formatSlotRange(orig.start_time, orig.end_time)}
                    </div>
                  )}
                </td>
                <td className="py-3.5 px-4">
                  <span className="inline-flex items-center rounded-lg bg-slate-900 text-white px-2.5 py-1 text-xs font-semibold">
                    {entry.class_name}
                  </span>
                </td>
                <td className="py-3.5 px-4">
                  <div className="flex items-center gap-1.5 font-semibold text-slate-900">
                    {entry.subject_name}
                    {isLab && <FlaskConical className="w-3.5 h-3.5 text-violet-600" aria-label="Laboratory session" />}
                  </div>
                  <div className="text-[11px] text-slate-500">
                    {entry.subject_code ? `${entry.subject_code} · ` : ''}
                    {entry.subject_type === 'practical' ? 'Practical Lab' : 'Theory'}
                  </div>
                </td>
                <td className="py-3.5 px-4">
                  <div className="flex items-center gap-1.5 font-medium text-slate-800">
                    <User className="w-3.5 h-3.5 text-slate-400" />
                    <span className={cn(orig && orig.faculty_name !== entry.faculty_name && 'text-indigo-700 font-semibold')}>
                      {entry.faculty_name}
                    </span>
                  </div>
                  {orig && orig.faculty_name !== entry.faculty_name && (
                    <div className="text-[11px] text-slate-400 line-through pl-5">{orig.faculty_name}</div>
                  )}
                </td>
                <td className="py-3.5 px-4">
                  <div className="flex items-center gap-1.5 font-medium text-slate-800">
                    <MapPin className="w-3.5 h-3.5 text-slate-400" />
                    <span className={cn(orig && orig.room_number !== entry.room_number && 'text-indigo-700 font-semibold')}>
                      {entry.room_number}
                    </span>
                  </div>
                  {orig && orig.room_number !== entry.room_number && (
                    <div className="text-[11px] text-slate-400 line-through pl-5">{orig.room_number}</div>
                  )}
                </td>
                <td className="py-3.5 px-4">
                  <StatusBadge status={st} />
                  {(entry.preview_explanation || entry.change_note) && (isModified || isUnresolved) && (
                    <p className="text-[11px] text-slate-500 mt-1 max-w-xs line-clamp-2" title={entry.preview_explanation || entry.change_note || ''}>
                      {entry.preview_explanation || entry.change_note}
                    </p>
                  )}
                </td>
                {(onEdit || onDelete) && (
                  <td className="py-3.5 px-4 text-right whitespace-nowrap">
                    <div className="inline-flex items-center gap-1">
                      {onEdit && (
                        <button
                          onClick={() => onEdit(entry)}
                          className="p-1.5 rounded-lg text-slate-400 hover:text-indigo-600 hover:bg-indigo-50 transition-colors"
                          title="Edit entry"
                        >
                          <Pencil className="w-4 h-4" />
                        </button>
                      )}
                      {onDelete && (
                        <button
                          onClick={() => onDelete(entry)}
                          className="p-1.5 rounded-lg text-slate-400 hover:text-rose-600 hover:bg-rose-50 transition-colors"
                          title="Delete entry"
                        >
                          <Trash2 className="w-4 h-4" />
                        </button>
                      )}
                    </div>
                  </td>
                )}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

