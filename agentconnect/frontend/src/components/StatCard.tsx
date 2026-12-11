import React from 'react';

export const StatCard: React.FC<{
  label: string;
  value: string | number;
  subtext?: string;
  accent?: 'indigo' | 'emerald' | 'amber' | 'rose' | 'slate';
  icon?: React.ReactNode;
  progress?: number; // 0..100 optional visual bar
}> = ({ label, value, subtext, accent = 'indigo', icon, progress }) => {
  const iconBgMap = {
    indigo: 'bg-indigo-50 text-indigo-600 ring-1 ring-indigo-100',
    emerald: 'bg-emerald-50 text-emerald-600 ring-1 ring-emerald-100',
    amber: 'bg-amber-50 text-amber-600 ring-1 ring-amber-100',
    rose: 'bg-rose-50 text-rose-600 ring-1 ring-rose-100',
    slate: 'bg-slate-100 text-slate-600 ring-1 ring-slate-200',
  };
  const barMap = {
    indigo: 'bg-gradient-to-r from-indigo-500 to-blue-500',
    emerald: 'bg-gradient-to-r from-emerald-500 to-teal-500',
    amber: 'bg-gradient-to-r from-amber-500 to-orange-500',
    rose: 'bg-gradient-to-r from-rose-500 to-pink-500',
    slate: 'bg-slate-400',
  };

  return (
    <div className="group bg-white rounded-2xl border border-slate-200/80 p-5 shadow-xs hover:shadow-md hover:border-indigo-200/80 transition-all duration-200">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
            {label}
          </div>
          <div className="mt-2 text-2xl font-bold tracking-tight text-slate-900">{value}</div>
        </div>
        {icon && (
          <div
            className={`w-10 h-10 shrink-0 rounded-xl flex items-center justify-center transition-transform duration-200 group-hover:scale-105 ${iconBgMap[accent]}`}
          >
            {icon}
          </div>
        )}
      </div>

      {subtext && <div className="mt-2 text-xs text-slate-500">{subtext}</div>}

      {typeof progress === 'number' && (
        <div className="mt-3 h-1.5 w-full rounded-full bg-slate-100 overflow-hidden">
          <div
            className={`h-full rounded-full transition-all duration-500 ${barMap[accent]}`}
            style={{ width: `${Math.max(4, Math.min(100, progress))}%` }}
          />
        </div>
      )}
    </div>
  );
};

export const StatusBadge: React.FC<{ status: string }> = ({ status }) => {
  const normalized = status.toLowerCase();
  const styles: Record<string, string> = {
    active: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    selected: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    delivered: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    inactive: 'bg-slate-100 text-slate-600 border-slate-200',
    pending: 'bg-amber-50 text-amber-700 border-amber-200',
    retrying: 'bg-amber-50 text-amber-700 border-amber-200',
    rejected: 'bg-rose-50 text-rose-700 border-rose-200',
    failed: 'bg-rose-50 text-rose-700 border-rose-200',
    suspended: 'bg-rose-50 text-rose-700 border-rose-200',
    circuit_open: 'bg-rose-50 text-rose-700 border-rose-200',
    filtered: 'bg-slate-100 text-slate-600 border-slate-200',
  };
  return (
    <span
      className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold border ${
        styles[normalized] || 'bg-slate-100 text-slate-700 border-slate-200'
      }`}
    >
      {status}
    </span>
  );
};
