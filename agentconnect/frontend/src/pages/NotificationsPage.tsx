import React, { useEffect, useState } from 'react';
import { RefreshCw, RotateCw } from 'lucide-react';
import { api } from '../services/api';
import type { WebhookDelivery } from '../types';
import { StatusBadge } from '../components/StatCard';

export const NotificationsPage: React.FC = () => {
  const [deliveries, setDeliveries] = useState<WebhookDelivery[]>(
    () => api.peek<WebhookDelivery[]>('/notifications') || [],
  );
  const [filter, setFilter] = useState('');
  const [retryingId, setRetryingId] = useState<string | null>(null);

  const load = async () => {
    const data = await api.listNotifications(filter || undefined);
    setDeliveries(data);
  };

  useEffect(() => {
    load();
  }, [filter]);

  const handleRetry = async (id: string) => {
    setRetryingId(id);
    try {
      await api.retryNotification(id);
      await load();
    } finally {
      setRetryingId(null);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-900">Webhook Notifications</h1>
          <p className="text-sm text-slate-500 mt-0.5">
            Track HMAC-SHA256 signed webhook deliveries, HTTP status codes, retry attempts, and circuit-breaker states.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <select
            value={filter}
            onChange={(e) => setFilter(e.target.value)}
            className="px-3 py-2 text-sm bg-white border border-slate-200 rounded-lg"
          >
            <option value="">All statuses</option>
            <option value="delivered">Delivered</option>
            <option value="pending">Pending</option>
            <option value="retrying">Retrying</option>
            <option value="failed">Failed</option>
            <option value="circuit_open">Circuit Open</option>
          </select>
          <button
            onClick={load}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg bg-white border border-slate-200 text-sm text-slate-700 hover:bg-slate-50"
          >
            <RefreshCw className="w-4 h-4" /> Refresh
          </button>
        </div>
      </div>

      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 text-xs uppercase text-slate-500 border-b border-slate-200">
              <tr>
                <th className="px-4 py-3">Target Agent</th>
                <th className="px-4 py-3">Post</th>
                <th className="px-3 py-3">Status</th>
                <th className="px-3 py-3 text-center">Attempts</th>
                <th className="px-3 py-3 text-center">HTTP Code</th>
                <th className="px-4 py-3">Timestamp / Error</th>
                <th className="px-4 py-3 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {deliveries.length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-4 py-8 text-center text-slate-500 text-sm">
                    No notification deliveries match this filter.
                  </td>
                </tr>
              ) : (
                deliveries.map((d) => (
                  <tr key={d.id}>
                    <td className="px-4 py-3">
                      <div className="font-medium text-slate-900">{d.target_company_name}</div>
                      <div className="text-xs font-mono text-slate-500 truncate max-w-[220px]">
                        {d.target_webhook_url}
                      </div>
                    </td>
                    <td className="px-4 py-3 max-w-xs truncate text-slate-700">{d.post_title}</td>
                    <td className="px-3 py-3">
                      <StatusBadge status={d.delivery_status} />
                    </td>
                    <td className="px-3 py-3 text-center font-mono text-xs">{d.attempts}</td>
                    <td className="px-3 py-3 text-center font-mono text-xs">
                      {d.response_code ?? '—'}
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-500">
                      <div>{new Date(d.delivered_at || d.created_at).toLocaleString()}</div>
                      {d.last_error && (
                        <div className="text-rose-600 truncate max-w-xs mt-0.5">{d.last_error}</div>
                      )}
                    </td>
                    <td className="px-4 py-3 text-right">
                      <button
                        onClick={() => handleRetry(d.id)}
                        disabled={retryingId === d.id}
                        className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg border border-slate-200 text-xs font-medium text-indigo-600 hover:bg-indigo-50 disabled:opacity-50"
                      >
                        <RotateCw className="w-3 h-3" />
                        {retryingId === d.id ? 'Retrying...' : 'Retry'}
                      </button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
