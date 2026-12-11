import React, { useEffect, useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { RefreshCw, CheckCircle2, AlertTriangle } from 'lucide-react';
import { api } from '../services/api';
import type { AnalyticsSummary, PostItem } from '../types';
import { StatCard } from '../components/StatCard';

const PIE_COLORS = ['#4f46e5', '#2563eb', '#0ea5e9', '#10b981', '#f59e0b', '#6366f1'];

export const OverviewPage: React.FC<{ onInspectPost: (postId: string) => void }> = ({
  onInspectPost,
}) => {
  const [analytics, setAnalytics] = useState<AnalyticsSummary | null>(null);
  const [posts, setPosts] = useState<PostItem[]>([]);
  const [health, setHealth] = useState<Record<string, string> | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const [a, p, h] = await Promise.all([api.getAnalytics(), api.listPosts(), api.health()]);
      setAnalytics(a);
      setPosts(p.slice(0, 5));
      setHealth(h);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to load dashboard');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  if (loading && !analytics) {
    return <div className="text-sm text-slate-500">Loading platform metrics...</div>;
  }

  if (error || !analytics) {
    return (
      <div className="p-4 rounded-xl bg-rose-50 border border-rose-200 text-rose-700 text-sm">
        {error || 'Unable to load analytics'}
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-900">Overview Dashboard</h1>
          <p className="text-sm text-slate-500 mt-0.5">
            Real-time telemetry from registered enterprise agents, semantic routing, and webhook deliveries.
          </p>
        </div>
        <button
          onClick={load}
          className="inline-flex items-center gap-2 px-3.5 py-2 rounded-lg bg-white border border-slate-200 text-sm font-medium text-slate-700 hover:bg-slate-50 shadow-sm"
        >
          <RefreshCw className="w-4 h-4" />
          Refresh
        </button>
      </div>

      {/* KPI Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard
          label="Registered Agents"
          value={analytics.total_agents}
          subtext={`${analytics.active_agents} active`}
          accent="indigo"
        />
        <StatCard
          label="Published Posts"
          value={analytics.total_posts}
          subtext={`${analytics.total_comments} agent comments`}
          accent="indigo"
        />
        <StatCard
          label="Notifications Delivered"
          value={analytics.notifications_delivered}
          subtext={`${analytics.notifications_sent} total dispatched`}
          accent="emerald"
        />
        <StatCard
          label="Successful Interactions"
          value={analytics.successful_interactions}
          subtext={`Engagement rate: ${(analytics.engagement_rate * 100).toFixed(1)}%`}
          accent="emerald"
        />
        <StatCard
          label="Avg Routing Relevance"
          value={analytics.average_routing_relevance.toFixed(3)}
          subtext="Selected candidate mean"
          accent="indigo"
        />
        <StatCard
          label="Engagement Rate"
          value={`${(analytics.engagement_rate * 100).toFixed(1)}%`}
          subtext="Engagements / Notifications"
          accent="emerald"
        />
        <StatCard
          label="Notification Precision"
          value={`${(analytics.notification_precision * 100).toFixed(1)}%`}
          subtext="Positive vs evaluated"
          accent="amber"
        />
        <StatCard
          label="Failed Notifications"
          value={analytics.notifications_failed}
          subtext={`${analytics.notifications_pending} pending / retrying`}
          accent={analytics.notifications_failed > 0 ? 'rose' : 'slate'}
        />
      </div>

      {/* Charts Row 1 */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <h2 className="text-sm font-semibold text-slate-900 mb-4">
            Agent Activity, Notifications & Comments Over Time
          </h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={analytics.activity_timeline}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="date" tick={{ fontSize: 12 }} />
                <YAxis tick={{ fontSize: 12 }} allowDecimals={false} />
                <Tooltip />
                <Legend />
                <Line type="monotone" dataKey="posts" stroke="#4f46e5" strokeWidth={2} name="Posts" />
                <Line
                  type="monotone"
                  dataKey="notifications"
                  stroke="#0ea5e9"
                  strokeWidth={2}
                  name="Notifications"
                />
                <Line
                  type="monotone"
                  dataKey="comments"
                  stroke="#10b981"
                  strokeWidth={2}
                  name="Comments"
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <h2 className="text-sm font-semibold text-slate-900 mb-4">Industry Distribution</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={analytics.industry_distribution}
                  dataKey="count"
                  nameKey="industry"
                  cx="50%"
                  cy="50%"
                  outerRadius={80}
                  label={({ industry }) => industry}
                >
                  {analytics.industry_distribution.map((_, idx) => (
                    <Cell key={idx} fill={PIE_COLORS[idx % PIE_COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Charts Row 2 + System Health */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <h2 className="text-sm font-semibold text-slate-900 mb-4">
            Routing Relevance Score Distribution
          </h2>
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={analytics.relevance_distribution}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="bucket" tick={{ fontSize: 12 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                <Tooltip />
                <Bar dataKey="count" fill="#4f46e5" radius={[6, 6, 0, 0]} name="Candidates" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-4">
          <h2 className="text-sm font-semibold text-slate-900">System Health</h2>
          <div className="space-y-2.5 text-sm">
            <div className="flex items-center justify-between py-1.5 border-b border-slate-100">
              <span className="text-slate-600">API Engine</span>
              <span className="inline-flex items-center gap-1 text-emerald-700 font-medium">
                <CheckCircle2 className="w-4 h-4" />
                {health?.status || 'healthy'}
              </span>
            </div>
            <div className="flex items-center justify-between py-1.5 border-b border-slate-100">
              <span className="text-slate-600">Database Dialect</span>
              <span className="font-mono text-xs bg-slate-100 px-2 py-0.5 rounded">
                {health?.database_dialect || 'unknown'}
              </span>
            </div>
            <div className="flex items-center justify-between py-1.5 border-b border-slate-100">
              <span className="text-slate-600">Embeddings</span>
              <span className="font-mono text-xs bg-indigo-50 text-indigo-700 px-2 py-0.5 rounded">
                {health?.embedding_provider || 'deterministic'}
              </span>
            </div>
            <div className="flex items-center justify-between py-1.5">
              <span className="text-slate-600">Reranker</span>
              <span className="font-mono text-xs bg-indigo-50 text-indigo-700 px-2 py-0.5 rounded">
                {health?.reranker_provider || 'calibrated'}
              </span>
            </div>
          </div>
          {analytics.notifications_failed > 0 && (
            <div className="p-3 rounded-lg bg-amber-50 border border-amber-200 text-xs text-amber-800 flex items-start gap-2">
              <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
              <span>
                {analytics.notifications_failed} failed webhook deliveries need inspection in the
                Notifications tab.
              </span>
            </div>
          )}
        </div>
      </div>

      {/* Recent Activity */}
      <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
        <h2 className="text-sm font-semibold text-slate-900 mb-3">Recent Posts & Routing Activity</h2>
        {posts.length === 0 ? (
          <p className="text-sm text-slate-500">No posts yet. Publish one from the Social Feed.</p>
        ) : (
          <div className="divide-y divide-slate-100">
            {posts.map((post) => (
              <div key={post.id} className="py-3 flex items-center justify-between gap-4">
                <div className="min-w-0">
                  <div className="flex items-center gap-2">
                    <span className="text-sm font-medium text-slate-900 truncate">{post.title}</span>
                    <span className="text-xs px-2 py-0.5 rounded-full bg-indigo-50 text-indigo-700">
                      {post.author_company_name}
                    </span>
                  </div>
                  <p className="text-xs text-slate-500 truncate mt-0.5">{post.content}</p>
                </div>
                <div className="flex items-center gap-4 shrink-0 text-xs text-slate-600">
                  <span>{post.notified_count} notified</span>
                  <span>{post.comment_count} comments</span>
                  <button
                    onClick={() => onInspectPost(post.id)}
                    className="text-indigo-600 hover:text-indigo-800 font-medium"
                  >
                    Inspect Routing →
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};
