import { cn } from '../lib/utils';

const STYLES: Record<string, string> = {
  original: 'bg-slate-100 text-slate-700 border-slate-200',
  modified: 'bg-indigo-50 text-indigo-700 border-indigo-200',
  unresolved: 'bg-rose-50 text-rose-700 border-rose-200',
  resolved: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  partial: 'bg-amber-50 text-amber-800 border-amber-200',
  pending: 'bg-amber-50 text-amber-800 border-amber-200',
  needs_clarification: 'bg-sky-50 text-sky-800 border-sky-200',
  rejected: 'bg-slate-100 text-slate-600 border-slate-200',
  draft: 'bg-amber-50 text-amber-800 border-amber-200',
  sent: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  failed: 'bg-rose-50 text-rose-700 border-rose-200',
  practical: 'bg-violet-50 text-violet-700 border-violet-200',
  theory: 'bg-blue-50 text-blue-700 border-blue-200',
  lab: 'bg-violet-50 text-violet-700 border-violet-200',
  classroom: 'bg-slate-100 text-slate-700 border-slate-200',
  active: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  inactive: 'bg-slate-100 text-slate-500 border-slate-200',
};

const LABELS: Record<string, string> = {
  needs_clarification: 'Needs Info',
  modified: 'Modified',
  original: 'Original',
  unresolved: 'Unresolved',
  resolved: 'Resolved',
  partial: 'Partial',
  pending: 'Pending Review',
  rejected: 'Rejected',
  draft: 'Draft (Ready to Copy)',
  sent: 'Sent',
  failed: 'Delivery Failed',
  practical: 'Practical / Lab',
  theory: 'Theory',
  lab: 'Laboratory',
  classroom: 'Classroom',
  active: 'Active',
  inactive: 'Inactive',
};

export function StatusBadge({ status, className }: { status: string; className?: string }) {
  const key = (status || '').toLowerCase();
  return (
    <span
      className={cn(
        'inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-[11px] font-semibold tracking-tight whitespace-nowrap',
        STYLES[key] || 'bg-slate-100 text-slate-700 border-slate-200',
        className
      )}
    >
      <span
        className={cn(
          'w-1.5 h-1.5 rounded-full',
          ['resolved', 'sent', 'active'].includes(key) && 'bg-emerald-500',
          ['modified', 'theory'].includes(key) && 'bg-indigo-500',
          ['unresolved', 'failed'].includes(key) && 'bg-rose-500',
          ['pending', 'partial', 'draft'].includes(key) && 'bg-amber-500',
          key === 'needs_clarification' && 'bg-sky-500',
          ['practical', 'lab'].includes(key) && 'bg-violet-500',
          ['original', 'rejected', 'classroom', 'inactive'].includes(key) && 'bg-slate-400'
        )}
      />
      {LABELS[key] || status}
    </span>
  );
}

