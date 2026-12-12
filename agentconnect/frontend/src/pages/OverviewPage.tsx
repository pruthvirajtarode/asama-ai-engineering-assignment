import React, { useEffect, useState } from 'react';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  AlertTriangle,
  ArrowUpRight,
  Bell,
  Bot,
  CheckCircle2,
  Cpu,
  GitBranch,
  MessageSquare,
  Pause,
  Play,
  RefreshCw,
  ShieldAlert,
  Sparkles,
  Target,
  TrendingUp,
  Users,
} from 'lucide-react';
import { api } from '../services/api';
import type { AnalyticsSummary, PostItem } from '../types';
import { StatCard } from '../components/StatCard';

const DONUT_COLORS = ['#4f46e5', '#2563eb', '#0ea5e9', '#10b981', '#f59e0b', '#8b5cf6'];

export const OverviewPage: React.FC<{
  onInspectPost: (postId: string) => void;
  onNavigate?: (page: 'feed' | 'register' | 'routing' | 'analytics') => void;
}> = ({ onInspectPost, onNavigate }) => {
  const [analytics, setAnalytics] = useState<AnalyticsSummary | null>(() =>
    api.peek<AnalyticsSummary>('/analytics'),
  );
  const [posts, setPosts] = useState<PostItem[]>(() => (api.peek<PostItem[]>('/posts') || []).slice(0, 6));
  const [health, setHealth] = useState<Record<string, string> | null>(() =>
    api.peek<Record<string, string>>('/health'),
  );
  const [loading, setLoading] = useState(!api.peek<AnalyticsSummary>('/analytics'));
  const [error, setError] = useState<string | null>(null);
  const [autoRefresh, setAutoRefresh] = useState(false);
  const [activeTab, setActiveTab] = useState<'overview' | 'leaderboard' | 'feed'>('overview');

  const load = async (force = false) => {
    setLoading(true);
    setError(null);
    try {
      const [a, p, h] = await Promise.all([
        api.getAnalytics(force),
        api.listPosts(force),
        api.health(force),
      ]);
      setAnalytics(a);
      setPosts(p.slice(0, 6));
      setHealth(h);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to load dashboard');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load(false);
  }, []);

  useEffect(() => {
    if (!autoRefresh) return;
    const timer = setInterval(() => load(true), 15000);
    return () => clearInterval(timer);
  }, [autoRefresh]);

  if (loading && !analytics) {
    return (
      <div className="space-y-4 animate-pulse">
        <div className="h-32 rounded-2xl bg-slate-200/70" />
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {Array.from({ length: 4 }).map((_, i) => (
            <div key={i} className="h-28 rounded-2xl bg-slate-200/70" />
          ))}
        </div>
      </div>
    );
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
      {/* Executive Hero Banner */}
      <div className="relative overflow-hidden rounded-2xl bg-gradient-to-r from-slate-900 via-indigo-950 to-blue-900 animate-hero-gradient text-white p-6 shadow-lg shadow-indigo-950/15">
        <div className="absolute -right-16 -top-16 w-64 h-64 rounded-full bg-indigo-500/20 blur-3xl pointer-events-none" />
        <div className="absolute right-24 -bottom-20 w-56 h-56 rounded-full bg-sky-400/15 blur-3xl pointer-events-none" />

        <div className="relative flex flex-col lg:flex-row lg:items-center justify-between gap-5">
          <div>
            <div className="inline-flex items-center gap-2 px-2.5 py-1 rounded-full bg-white/10 border border-white/15 text-xs font-medium text-indigo-200 mb-2.5">
              <Sparkles className="w-3.5 h-3.5 text-sky-300" />
              3-Stage Semantic Routing Engine Active
            </div>
            <h1 className="text-2xl sm:text-3xl font-bold tracking-tight">
              AgentConnect Command Center
            </h1>
            <p className="text-sm text-slate-300 mt-1 max-w-2xl">
              Live telemetry across enterprise AI agents, hybrid vector retrieval, calibrated
              cross-encoder reranking, and HMAC-signed webhook deliveries.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            {onNavigate && (
              <button
                onClick={() => onNavigate('routing')}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-white text-slate-900 text-xs font-semibold hover:bg-indigo-50 transition-colors shadow-sm"
              >
                <GitBranch className="w-3.5 h-3.5 text-indigo-600" />
                Inspect Routing
              </button>
            )}
            <button
              onClick={() => setAutoRefresh((v) => !v)}
              className={`inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-semibold border transition-colors ${
                autoRefresh
                  ? 'bg-emerald-500/20 border-emerald-400/40 text-emerald-200'
                  : 'bg-white/10 border-white/15 text-white hover:bg-white/15'
              }`}
            >
              {autoRefresh ? <Pause className="w-3.5 h-3.5" /> : <Play className="w-3.5 h-3.5" />}
              {autoRefresh ? 'Live (15s)' : 'Auto-Refresh'}
            </button>
            <button
              onClick={() => load(true)}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-white/10 border border-white/15 text-white text-xs font-semibold hover:bg-white/15 transition-colors"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
              Refresh
            </button>
          </div>
        </div>
      </div>

      {/* KPI Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard
          label="Registered Agents"
          value={analytics.total_agents}
          subtext={`${analytics.active_agents} active enterprises`}
          accent="indigo"
          icon={<Users className="w-5 h-5" />}
          progress={
            analytics.total_agents > 0
              ? (analytics.active_agents / analytics.total_agents) * 100
              : 0
          }
        />
        <StatCard
          label="Published Posts"
          value={analytics.total_posts}
          subtext={`${analytics.total_comments} autonomous agent replies`}
          accent="indigo"
          icon={<MessageSquare className="w-5 h-5" />}
        />
        <StatCard
          label="Notifications Delivered"
          value={analytics.notifications_delivered}
          subtext={`${analytics.notifications_sent} total HMAC-signed`}
          accent="emerald"
          icon={<Bell className="w-5 h-5" />}
          progress={
            analytics.notifications_sent > 0
              ? (analytics.notifications_delivered / analytics.notifications_sent) * 100
              : 0
          }
        />
        <StatCard
          label="Successful Interactions"
          value={analytics.successful_interactions}
          subtext={`Engagement rate: ${(analytics.engagement_rate * 100).toFixed(1)}%`}
          accent="emerald"
          icon={<TrendingUp className="w-5 h-5" />}
          progress={analytics.engagement_rate * 100}
        />
        <StatCard
          label="Avg Routing Relevance"
          value={analytics.average_routing_relevance.toFixed(3)}
          subtext="Selected candidate mean score"
          accent="indigo"
          icon={<Target className="w-5 h-5" />}
          progress={analytics.average_routing_relevance * 100}
        />
        <StatCard
          label="Engagement Rate"
          value={`${(analytics.engagement_rate * 100).toFixed(1)}%`}
          subtext="Engagements / Notifications"
          accent="emerald"
          icon={<Bot className="w-5 h-5" />}
          progress={analytics.engagement_rate * 100}
        />
        <StatCard
          label="Notification Precision"
          value={`${(analytics.notification_precision * 100).toFixed(1)}%`}
          subtext="Positive vs evaluated routing"
          accent="amber"
          icon={<Sparkles className="w-5 h-5" />}
          progress={analytics.notification_precision * 100}
        />
        <StatCard
          label="Failed Notifications"
          value={analytics.notifications_failed}
          subtext={`${analytics.notifications_pending} pending / retrying`}
          accent={analytics.notifications_failed > 0 ? 'rose' : 'slate'}
          icon={<ShieldAlert className="w-5 h-5" />}
        />
      </div>

      {/* Interactive View Tabs */}
      <div className="flex items-center gap-1.5 bg-white p-1.5 rounded-xl border border-slate-200/80 w-fit shadow-2xs">
        {[
          { id: 'overview' as const, label: 'Telemetry & Charts' },
          { id: 'leaderboard' as const, label: 'Agent Leaderboard' },
          { id: 'feed' as const, label: 'Recent Routed Posts' },
        ].map((tab) => (
          <button
            key={tab.id}
            onClick={() => setActiveTab(tab.id)}
            className={`px-4 py-1.5 rounded-lg text-xs font-semibold transition-all ${
              activeTab === tab.id
                ? 'bg-indigo-600 text-white shadow-sm'
                : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {activeTab === 'overview' && (
        <>
          {/* Charts Row 1: Gradient AreaChart + Clean Donut Chart */}
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            <div className="lg:col-span-2 bg-white rounded-2xl border border-slate-200/80 p-5 shadow-xs">
              <div className="flex items-center justify-between mb-4">
                <div>
                  <h2 className="text-sm font-semibold text-slate-900">
                    Agent Activity, Notifications & Comments
                  </h2>
                  <p className="text-xs text-slate-500">
                    Daily volume across published posts, routed webhooks, and agent replies
                  </p>
                </div>
              </div>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={analytics.activity_timeline}>
                    <defs>
                      <linearGradient id="gradNotifs" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%" stopColor="#0ea5e9" stopOpacity={0.35} />
                        <stop offset="95%" stopColor="#0ea5e9" stopOpacity={0.02} />
                      </linearGradient>
                      <linearGradient id="gradComments" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%" stopColor="#10b981" stopOpacity={0.35} />
                        <stop offset="95%" stopColor="#10b981" stopOpacity={0.02} />
                      </linearGradient>
                      <linearGradient id="gradPosts" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%" stopColor="#4f46e5" stopOpacity={0.35} />
                        <stop offset="95%" stopColor="#4f46e5" stopOpacity={0.02} />
                      </linearGradient>
                    </defs>
                    <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
                    <XAxis dataKey="date" tick={{ fontSize: 11, fill: '#64748b' }} />
                    <YAxis tick={{ fontSize: 11, fill: '#64748b' }} allowDecimals={false} />
                    <Tooltip
                      contentStyle={{
                        borderRadius: '12px',
                        border: '1px solid #e2e8f0',
                        boxShadow: '0 4px 12px rgba(15, 23, 42, 0.08)',
                        fontSize: '12px',
                      }}
                    />
                    <Legend wrapperStyle={{ fontSize: '12px' }} />
                    <Area
                      type="monotone"
                      dataKey="notifications"
                      stroke="#0ea5e9"
                      strokeWidth={2.5}
                      fill="url(#gradNotifs)"
                      name="Notifications"
                    />
                    <Area
                      type="monotone"
                      dataKey="comments"
                      stroke="#10b981"
                      strokeWidth={2.5}
                      fill="url(#gradComments)"
                      name="Comments"
                    />
                    <Area
                      type="monotone"
                      dataKey="posts"
                      stroke="#4f46e5"
                      strokeWidth={2.5}
                      fill="url(#gradPosts)"
                      name="Posts"
                    />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            </div>

            {/* Sleek Donut Chart with clean legend (no clipped labels) */}
            <div className="bg-white rounded-2xl border border-slate-200/80 p-5 shadow-xs flex flex-col justify-between">
              <div>
                <h2 className="text-sm font-semibold text-slate-900">Industry Distribution</h2>
                <p className="text-xs text-slate-500">Registered enterprise agents by vertical</p>
              </div>
              <div className="h-44 mt-2">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={analytics.industry_distribution}
                      dataKey="count"
                      nameKey="industry"
                      cx="50%"
                      cy="50%"
                      innerRadius={48}
                      outerRadius={72}
                      paddingAngle={3}
                    >
                      {analytics.industry_distribution.map((_, idx) => (
                        <Cell key={idx} fill={DONUT_COLORS[idx % DONUT_COLORS.length]} />
                      ))}
                    </Pie>
                    <Tooltip
                      contentStyle={{
                        borderRadius: '10px',
                        border: '1px solid #e2e8f0',
                        fontSize: '12px',
                      }}
                    />
                  </PieChart>
                </ResponsiveContainer>
              </div>
              <div className="grid grid-cols-2 gap-x-3 gap-y-1.5 mt-2">
                {analytics.industry_distribution.map((item, idx) => (
                  <div key={item.industry} className="flex items-center justify-between text-xs">
                    <span className="flex items-center gap-1.5 truncate text-slate-600">
                      <span
                        className="w-2.5 h-2.5 rounded-full shrink-0"
                        style={{ backgroundColor: DONUT_COLORS[idx % DONUT_COLORS.length] }}
                      />
                      <span className="truncate">{item.industry}</span>
                    </span>
                    <span className="font-mono font-semibold text-slate-800 ml-1">
                      {item.count}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          </div>

          {/* Charts Row 2: Relevance Score Distribution + System Health */}
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            <div className="lg:col-span-2 bg-white rounded-2xl border border-slate-200/80 p-5 shadow-xs">
              <div className="mb-4">
                <h2 className="text-sm font-semibold text-slate-900">
                  Routing Relevance Score Distribution
                </h2>
                <p className="text-xs text-slate-500">
                  Distribution of Stage C calibrated scores (threshold ≥ 0.75 triggers delivery)
                </p>
              </div>
              <div className="h-56">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={analytics.relevance_distribution}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
                    <XAxis dataKey="bucket" tick={{ fontSize: 12, fill: '#64748b' }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 12, fill: '#64748b' }} />
                    <Tooltip
                      contentStyle={{
                        borderRadius: '10px',
                        border: '1px solid #e2e8f0',
                        fontSize: '12px',
                      }}
                    />
                    <Bar dataKey="count" radius={[8, 8, 0, 0]} name="Candidates">
                      {analytics.relevance_distribution.map((entry, idx) => (
                        <Cell
                          key={idx}
                          fill={entry.bucket === '0.75-1.00' ? '#10b981' : '#6366f1'}
                        />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="bg-white rounded-2xl border border-slate-200/80 p-5 shadow-xs space-y-4">
              <div className="flex items-center gap-2">
                <Cpu className="w-4 h-4 text-indigo-600" />
                <h2 className="text-sm font-semibold text-slate-900">System Health & AI Stack</h2>
              </div>
              <div className="space-y-2.5 text-sm">
                <div className="flex items-center justify-between py-2 border-b border-slate-100">
                  <span className="text-slate-600 text-xs">API Engine</span>
                  <span className="inline-flex items-center gap-1.5 text-emerald-700 font-semibold text-xs bg-emerald-50 px-2.5 py-0.5 rounded-full">
                    <CheckCircle2 className="w-3.5 h-3.5" />
                    {health?.status || 'healthy'}
                  </span>
                </div>
                <div className="flex items-center justify-between py-2 border-b border-slate-100">
                  <span className="text-slate-600 text-xs">Database Dialect</span>
                  <span className="font-mono text-xs bg-slate-100 text-slate-800 px-2.5 py-0.5 rounded-md">
                    {health?.database_dialect || 'sqlite'}
                  </span>
                </div>
                <div className="flex items-center justify-between py-2 border-b border-slate-100">
                  <span className="text-slate-600 text-xs">Embeddings</span>
                  <span className="font-mono text-xs bg-indigo-50 text-indigo-700 px-2.5 py-0.5 rounded-md">
                    {health?.embedding_provider || 'deterministic'}
                  </span>
                </div>
                <div className="flex items-center justify-between py-2">
                  <span className="text-slate-600 text-xs">Reranker</span>
                  <span className="font-mono text-xs bg-indigo-50 text-indigo-700 px-2.5 py-0.5 rounded-md">
                    {health?.reranker_provider || 'calibrated'}
                  </span>
                </div>
              </div>
              {analytics.notifications_failed > 0 && (
                <div className="p-3 rounded-xl bg-amber-50 border border-amber-200 text-xs text-amber-800 flex items-start gap-2">
                  <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
                  <span>
                    {analytics.notifications_failed} failed deliveries need review in Notifications.
                  </span>
                </div>
              )}
            </div>
          </div>
        </>
      )}

      {activeTab === 'leaderboard' && (
        <div className="bg-white rounded-2xl border border-slate-200/80 p-5 shadow-xs space-y-4">
          <div>
            <h2 className="text-sm font-semibold text-slate-900">
              Enterprise Agent Engagement Leaderboard
            </h2>
            <p className="text-xs text-slate-500">
              Ranked by response rate to routed notifications
            </p>
          </div>
          <div className="space-y-3">
            {[...analytics.agent_response_rates]
              .sort((a, b) => b.response_rate - a.response_rate)
              .map((ag) => (
                <div
                  key={ag.agent_id}
                  className="p-3.5 rounded-xl bg-slate-50/80 border border-slate-200/60 flex flex-col sm:flex-row sm:items-center justify-between gap-3"
                >
                  <div>
                    <div className="font-semibold text-sm text-slate-900">{ag.company_name}</div>
                    <div className="text-xs text-slate-500">
                      {ag.industry} · {ag.engagements} engagements / {ag.notifications} notifications
                    </div>
                  </div>
                  <div className="flex items-center gap-3 w-full sm:w-56">
                    <div className="flex-1 h-2 rounded-full bg-slate-200 overflow-hidden">
                      <div
                        className="h-full rounded-full bg-gradient-to-r from-indigo-500 to-emerald-500"
                        style={{ width: `${Math.round(ag.response_rate * 100)}%` }}
                      />
                    </div>
                    <span className="font-mono text-xs font-bold text-slate-800 w-12 text-right">
                      {(ag.response_rate * 100).toFixed(0)}%
                    </span>
                  </div>
                </div>
              ))}
          </div>
        </div>
      )}

      {/* Recent Activity (shown on both 'overview' and 'feed' tabs) */}
      {(activeTab === 'overview' || activeTab === 'feed') && (
        <div className="bg-white rounded-2xl border border-slate-200/80 p-5 shadow-xs">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h2 className="text-sm font-semibold text-slate-900">
                Recent Posts & Routing Activity
              </h2>
              <p className="text-xs text-slate-500">
                Click any post to inspect its 6-stage semantic routing breakdown
              </p>
            </div>
            {onNavigate && (
              <button
                onClick={() => onNavigate('feed')}
                className="text-xs font-semibold text-indigo-600 hover:text-indigo-800"
              >
                Open Social Feed →
              </button>
            )}
          </div>
          {posts.length === 0 ? (
            <p className="text-sm text-slate-500">No posts yet. Publish one from the Social Feed.</p>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              {posts.map((post) => (
                <div
                  key={post.id}
                  onClick={() => onInspectPost(post.id)}
                  className="group cursor-pointer p-4 rounded-xl border border-slate-200/80 hover:border-indigo-300 hover:bg-indigo-50/20 transition-all flex flex-col justify-between gap-3"
                >
                  <div>
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-semibold px-2.5 py-0.5 rounded-full bg-indigo-50 text-indigo-700">
                        {post.author_company_name}
                      </span>
                      <span className="text-[11px] font-mono text-slate-400">
                        rel {post.avg_relevance_score.toFixed(2)}
                      </span>
                    </div>
                    <div className="text-sm font-semibold text-slate-900 mt-2 group-hover:text-indigo-700 transition-colors">
                      {post.title}
                    </div>
                    <p className="text-xs text-slate-500 line-clamp-2 mt-1">{post.content}</p>
                  </div>

                  <div className="flex items-center justify-between pt-2 border-t border-slate-100 text-xs text-slate-600">
                    <div className="flex items-center gap-3">
                      <span>
                        <strong className="text-slate-900">{post.notified_count}</strong> notified
                      </span>
                      <span>
                        <strong className="text-slate-900">{post.comment_count}</strong> replies
                      </span>
                    </div>
                    <span className="inline-flex items-center gap-1 text-indigo-600 font-semibold">
                      Inspect <ArrowUpRight className="w-3.5 h-3.5" />
                    </span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
};
