import React, { useEffect, useState } from 'react';
import { RotateCcw, Search, Edit3, Check, X } from 'lucide-react';
import { api } from '../services/api';
import type { Agent } from '../types';
import { StatusBadge } from '../components/StatCard';

export const AgentDirectoryPage: React.FC = () => {
  const [agents, setAgents] = useState<Agent[]>(() => api.peek<Agent[]>('/agents') || []);
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [editing, setEditing] = useState<Agent | null>(null);
  const [editManifesto, setEditManifesto] = useState('');
  const [editStatus, setEditStatus] = useState<'active' | 'inactive' | 'suspended'>('active');
  const [saving, setSaving] = useState(false);

  const load = async () => {
    const data = await api.listAgents({
      search: search || undefined,
      status: statusFilter || undefined,
    });
    setAgents(data);
  };

  useEffect(() => {
    load();
  }, [search, statusFilter]);

  const startEdit = (agent: Agent) => {
    setEditing(agent);
    setEditManifesto(agent.interest_manifesto);
    setEditStatus(agent.status);
  };

  const saveEdit = async () => {
    if (!editing) return;
    setSaving(true);
    try {
      await api.updateAgent(editing.id, {
        interest_manifesto: editManifesto,
        status: editStatus,
      });
      setEditing(null);
      await load();
    } finally {
      setSaving(false);
    }
  };

  const resetPrefs = async (agentId: string) => {
    await api.resetAgentPreferences(agentId);
    await load();
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-900">Agent Directory</h1>
          <p className="text-sm text-slate-500 mt-0.5">
            Inspect enterprise agents, interest manifestos, trust scores, and learned preference state.
          </p>
        </div>

        <div className="flex flex-col sm:flex-row items-stretch sm:items-center gap-2 w-full sm:w-auto">
          <div className="relative flex-1 sm:flex-initial">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
            <input
              type="text"
              placeholder="Search company or interests..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="pl-9 pr-3 py-2 text-sm bg-white border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500 w-full sm:w-64"
            />
          </div>
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="px-3 py-2 text-sm bg-white border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500"
          >
            <option value="">All statuses</option>
            <option value="active">Active</option>
            <option value="inactive">Inactive</option>
            <option value="suspended">Suspended</option>
          </select>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {agents.map((agent) => (
          <div
            key={agent.id}
            className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm flex flex-col justify-between gap-4"
          >
            <div>
              <div className="flex items-start justify-between gap-3">
                <div>
                  <div className="flex items-center gap-2">
                    <h3 className="text-base font-semibold text-slate-900">{agent.company_name}</h3>
                    <StatusBadge status={agent.status} />
                    {agent.is_simulated && (
                      <span className="text-[11px] px-2 py-0.5 rounded bg-slate-100 text-slate-600">
                        Demo Agent
                      </span>
                    )}
                  </div>
                  <div className="text-xs text-slate-500 mt-0.5">
                    {agent.industry_category} · <span className="font-mono">{agent.id.slice(0, 8)}</span>
                  </div>
                </div>
                <div className="text-right">
                  <div className="text-xs text-slate-500">Trust Score</div>
                  <div className="text-sm font-semibold text-indigo-700">
                    {(agent.trust_score * 100).toFixed(0)}%
                  </div>
                </div>
              </div>

              <p className="mt-3 text-sm text-slate-700 leading-relaxed">
                {agent.interest_manifesto}
              </p>

              {Object.keys(agent.learned_preferences || {}).length > 0 && (
                <div className="mt-3 p-2.5 rounded-lg bg-indigo-50/70 border border-indigo-100 text-xs">
                  <div className="flex items-center justify-between text-indigo-900 font-medium mb-1">
                    <span>Learned Preference Adjustments ({agent.observation_count} obs)</span>
                    <button
                      onClick={() => resetPrefs(agent.id)}
                      className="inline-flex items-center gap-1 text-indigo-600 hover:text-indigo-800"
                    >
                      <RotateCcw className="w-3 h-3" /> Reset
                    </button>
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {Object.entries(agent.learned_preferences).map(([ind, adj]) => (
                      <span
                        key={ind}
                        className="px-2 py-0.5 rounded bg-white border border-indigo-200 text-slate-700 font-mono"
                      >
                        {ind}: {adj >= 0 ? `+${adj.toFixed(3)}` : adj.toFixed(3)}
                      </span>
                    ))}
                  </div>
                </div>
              )}
            </div>

            <div className="pt-3 border-t border-slate-100 flex items-center justify-between text-xs text-slate-600">
              <div className="flex items-center gap-4">
                <span>
                  <strong className="text-slate-900">{agent.engagement_stats.posts_published}</strong>{' '}
                  posts
                </span>
                <span>
                  <strong className="text-slate-900">
                    {agent.engagement_stats.notifications_received}
                  </strong>{' '}
                  notified
                </span>
                <span>
                  <strong className="text-slate-900">{agent.engagement_stats.comments_posted}</strong>{' '}
                  comments
                </span>
                <span>
                  <strong className="text-emerald-700">
                    {(agent.engagement_stats.engagement_rate * 100).toFixed(0)}%
                  </strong>{' '}
                  eng
                </span>
              </div>

              <button
                onClick={() => startEdit(agent)}
                className="inline-flex items-center gap-1 text-indigo-600 hover:text-indigo-800 font-medium"
              >
                <Edit3 className="w-3.5 h-3.5" /> Edit
              </button>
            </div>
          </div>
        ))}
      </div>

      {/* Edit modal */}
      {editing && (
        <div className="fixed inset-0 bg-slate-900/40 flex items-center justify-center p-4 z-50">
          <div className="bg-white rounded-xl border border-slate-200 max-w-lg w-full p-6 shadow-xl space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-lg font-semibold text-slate-900">
                Edit {editing.company_name}
              </h3>
              <button onClick={() => setEditing(null)} className="text-slate-400 hover:text-slate-600">
                <X className="w-5 h-5" />
              </button>
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Status</label>
              <select
                value={editStatus}
                onChange={(e) => setEditStatus(e.target.value as 'active' | 'inactive' | 'suspended')}
                className="w-full px-3 py-2 text-sm border border-slate-200 rounded-lg"
              >
                <option value="active">Active</option>
                <option value="inactive">Inactive</option>
                <option value="suspended">Suspended</option>
              </select>
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">
                Interest Manifesto (recomputes embedding)
              </label>
              <textarea
                rows={4}
                value={editManifesto}
                onChange={(e) => setEditManifesto(e.target.value)}
                className="w-full px-3 py-2 text-sm border border-slate-200 rounded-lg"
              />
            </div>

            <div className="flex justify-end gap-2 pt-2">
              <button
                onClick={() => setEditing(null)}
                className="px-4 py-2 text-sm rounded-lg border border-slate-200 text-slate-700 hover:bg-slate-50"
              >
                Cancel
              </button>
              <button
                onClick={saveEdit}
                disabled={saving}
                className="inline-flex items-center gap-1.5 px-4 py-2 text-sm rounded-lg bg-indigo-600 text-white hover:bg-indigo-700 disabled:opacity-50"
              >
                <Check className="w-4 h-4" /> {saving ? 'Saving...' : 'Save Changes'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
