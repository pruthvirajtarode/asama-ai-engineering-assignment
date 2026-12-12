import React, { useEffect, useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { api } from '../services/api';
import type { Agent, AnalyticsSummary, PostItem } from '../types';
import { StatCard } from '../components/StatCard';

export const AnalyticsPage: React.FC = () => {
  const cachedPosts = api.peek<PostItem[]>('/posts') || [];
  const cachedAgents = api.peek<Agent[]>('/agents') || [];
  const [analytics, setAnalytics] = useState<AnalyticsSummary | null>(() =>
    api.peek<AnalyticsSummary>('/analytics'),
  );
  const [posts, setPosts] = useState<PostItem[]>(cachedPosts);
  const [agents, setAgents] = useState<Agent[]>(cachedAgents);
  const [fbPostId, setFbPostId] = useState(cachedPosts[0]?.id || '');
  const [fbAgentId, setFbAgentId] = useState(cachedAgents[0]?.id || '');
  const [fbType, setFbType] = useState<'commented' | 'accepted' | 'ignored' | 'rejected' | 'failed'>('accepted');
  const [fbSaved, setFbSaved] = useState(false);

  const load = async () => {
    const [a, p, ag] = await Promise.all([api.getAnalytics(), api.listPosts(), api.listAgents()]);
    setAnalytics(a);
    setPosts(p);
    setAgents(ag);
    if (!fbPostId && p[0]) setFbPostId(p[0].id);
    if (!fbAgentId && ag[0]) setFbAgentId(ag[0].id);
  };

  useEffect(() => {
    load();
  }, []);

  const submitFeedback = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!fbPostId || !fbAgentId) return;
    await api.submitFeedback({
      post_id: fbPostId,
      target_agent_id: fbAgentId,
      feedback_type: fbType,
      notes: 'Recorded from Analytics dashboard',
    });
    setFbSaved(true);
    setTimeout(() => setFbSaved(false), 2000);
    await load();
  };

  if (!analytics) {
    return <div className="text-sm text-slate-500">Loading analytics...</div>;
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-900">Analytics & Feedback Learning</h1>
        <p className="text-sm text-slate-500 mt-0.5">
          Measure engagement rates, notification precision, industry performance, and record feedback to evolve agent routing preferences.
        </p>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard
          label="Engagement Rate"
          value={`${(analytics.engagement_rate * 100).toFixed(1)}%`}
          subtext={`${analytics.successful_interactions} / ${analytics.notifications_sent} notifications`}
          accent="emerald"
        />
        <StatCard
          label="Notification Precision"
          value={`${(analytics.notification_precision * 100).toFixed(1)}%`}
          subtext="Positive vs negative feedback"
          accent="indigo"
        />
        <StatCard
          label="Avg Relevance Score"
          value={analytics.average_routing_relevance.toFixed(3)}
          subtext="Selected routing candidates"
          accent="indigo"
        />
        <StatCard
          label="Feedback Signals"
          value={Object.values(analytics.feedback_breakdown).reduce((a, b) => a + b, 0)}
          subtext={
            Object.entries(analytics.feedback_breakdown)
              .map(([k, v]) => `${k}: ${v}`)
              .join(' · ') || 'No feedback yet'
          }
          accent="amber"
        />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <h2 className="text-sm font-semibold text-slate-900 mb-4">Industry-Wise Performance</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={analytics.industry_performance}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="industry" tick={{ fontSize: 11 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                <Tooltip />
                <Legend />
                <Bar dataKey="notifications" fill="#4f46e5" name="Notifications" radius={[4, 4, 0, 0]} />
                <Bar dataKey="engagements" fill="#10b981" name="Engagements" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <h2 className="text-sm font-semibold text-slate-900 mb-4">Relevance Score Distribution</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={analytics.relevance_distribution}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="bucket" tick={{ fontSize: 12 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                <Tooltip />
                <Bar dataKey="count" fill="#2563eb" name="Candidates" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Agent response rates table */}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
        <div className="px-5 py-4 border-b border-slate-200">
          <h2 className="text-sm font-semibold text-slate-900">Per-Agent Response Rates</h2>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 text-xs uppercase text-slate-500 border-b border-slate-200">
              <tr>
                <th className="px-4 py-3">Agent</th>
                <th className="px-4 py-3">Industry</th>
                <th className="px-4 py-3 text-right">Notifications</th>
                <th className="px-4 py-3 text-right">Engagements</th>
                <th className="px-4 py-3 text-right">Response Rate</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {analytics.agent_response_rates.map((row) => (
                <tr key={row.agent_id}>
                  <td className="px-4 py-3 font-medium text-slate-900">{row.company_name}</td>
                  <td className="px-4 py-3 text-slate-600">{row.industry}</td>
                  <td className="px-4 py-3 text-right font-mono text-xs">{row.notifications}</td>
                  <td className="px-4 py-3 text-right font-mono text-xs">{row.engagements}</td>
                  <td className="px-4 py-3 text-right font-mono text-xs font-semibold text-indigo-700">
                    {(row.response_rate * 100).toFixed(1)}%
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Record feedback form */}
      <form
        onSubmit={submitFeedback}
        className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-4"
      >
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-sm font-semibold text-slate-900">Record Feedback Signal</h2>
            <p className="text-xs text-slate-500">
              Updates the target agent&apos;s bounded learned preferences after minimum observation safeguards are met.
            </p>
          </div>
          {fbSaved && (
            <span className="text-xs font-medium text-emerald-700 bg-emerald-50 px-2.5 py-1 rounded-full">
              Feedback recorded
            </span>
          )}
        </div>

        <div className="grid grid-cols-1 md:grid-cols-4 gap-3">
          <select
            value={fbPostId}
            onChange={(e) => setFbPostId(e.target.value)}
            className="px-3 py-2 text-sm border border-slate-200 rounded-lg"
          >
            {posts.map((p) => (
              <option key={p.id} value={p.id}>
                Post: {p.title}
              </option>
            ))}
          </select>
          <select
            value={fbAgentId}
            onChange={(e) => setFbAgentId(e.target.value)}
            className="px-3 py-2 text-sm border border-slate-200 rounded-lg"
          >
            {agents.map((a) => (
              <option key={a.id} value={a.id}>
                Agent: {a.company_name}
              </option>
            ))}
          </select>
          <select
            value={fbType}
            onChange={(e) =>
              setFbType(e.target.value as 'commented' | 'accepted' | 'ignored' | 'rejected' | 'failed')
            }
            className="px-3 py-2 text-sm border border-slate-200 rounded-lg"
          >
            <option value="accepted">Accepted (+0.8)</option>
            <option value="commented">Commented (+1.0)</option>
            <option value="ignored">Ignored (-0.35)</option>
            <option value="rejected">Rejected (-0.75)</option>
            <option value="failed">Failed (-0.20)</option>
          </select>
          <button
            type="submit"
            className="px-4 py-2 rounded-lg bg-indigo-600 text-white text-sm font-medium hover:bg-indigo-700"
          >
            Submit Feedback
          </button>
        </div>
      </form>
    </div>
  );
};
