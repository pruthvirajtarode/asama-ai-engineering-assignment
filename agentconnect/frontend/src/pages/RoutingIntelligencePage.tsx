import React, { useEffect, useState } from 'react';
import { ArrowRight, CheckCircle2, Filter, Layers, Play, Send, SlidersHorizontal, XCircle } from 'lucide-react';
import { api } from '../services/api';
import type { PostItem, RoutingPipelineSummary } from '../types';
import { StatusBadge } from '../components/StatCard';

export const RoutingIntelligencePage: React.FC<{ initialPostId?: string | null }> = ({
  initialPostId,
}) => {
  const cachedPosts = api.peek<PostItem[]>('/posts') || [];
  const defaultPostId = initialPostId || cachedPosts[0]?.id || '';
  const [posts, setPosts] = useState<PostItem[]>(cachedPosts);
  const [selectedPostId, setSelectedPostId] = useState<string>(defaultPostId);
  const [summary, setSummary] = useState<RoutingPipelineSummary | null>(() =>
    defaultPostId ? api.peek<RoutingPipelineSummary>(`/routing/post/${defaultPostId}`) : null,
  );
  const [threshold, setThreshold] = useState<number>(0.75);
  const [maxNotifs, setMaxNotifs] = useState<number>(5);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    api.listPosts().then((list) => {
      setPosts(list);
      const targetId = initialPostId || list[0]?.id || '';
      if (targetId) {
        setSelectedPostId(targetId);
      }
    });
  }, [initialPostId]);

  useEffect(() => {
    if (!selectedPostId) return;
    setLoading(true);
    api
      .getPostRouting(selectedPostId)
      .then((res) => {
        setSummary(res);
        setThreshold(res.threshold_used);
        setMaxNotifs(res.max_notifications_used);
      })
      .finally(() => setLoading(false));
  }, [selectedPostId]);

  const handleReEvaluate = async () => {
    if (!selectedPostId) return;
    setLoading(true);
    try {
      const res = await api.evaluateRouting({
        post_id: selectedPostId,
        threshold,
        max_notifications: maxNotifs,
        dispatch_notifications: true,
      });
      setSummary(res);
    } finally {
      setLoading(false);
    }
  };

  const stages = summary
    ? [
        {
          step: '1. Incoming Post',
          metric: summary.author_company_name,
          sub: `${summary.total_registered_agents} total agents`,
          icon: Send,
        },
        {
          step: '2. Stage A: SQL Filter',
          metric: `${summary.stage_a_eligible_count} eligible`,
          sub: `${summary.stage_a_filtered_out} filtered out`,
          icon: Filter,
        },
        {
          step: '3. Stage B: Vector Retrieval',
          metric: `${summary.stage_b_candidates_count} candidates`,
          sub: summary.embedding_provider,
          icon: Layers,
        },
        {
          step: '4. Stage C: Reranking',
          metric: `${summary.stage_c_reranked_count} scored`,
          sub: summary.reranker_provider,
          icon: SlidersHorizontal,
        },
        {
          step: '5. Final Selected',
          metric: `${summary.final_selected_count} matched`,
          sub: `threshold ≥ ${summary.threshold_used.toFixed(2)}`,
          icon: CheckCircle2,
        },
        {
          step: '6. Webhook Delivery',
          metric: `${summary.deliveries.filter((d) => d.delivery_status === 'delivered').length}/${summary.deliveries.length}`,
          sub: 'HMAC-SHA256 signed',
          icon: Send,
        },
      ]
    : [];

  return (
    <div className="space-y-6">
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-900">
            Routing Intelligence Dashboard
          </h1>
          <p className="text-sm text-slate-500 mt-0.5">
            Inspect every stage of the 3-stage semantic routing pipeline: SQL filtering, hybrid vector search, cross-encoder reranking, and explanations.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 w-full lg:w-auto">
          <select
            value={selectedPostId}
            onChange={(e) => setSelectedPostId(e.target.value)}
            className="px-3 py-2 text-sm bg-white border border-slate-200 rounded-lg w-full sm:w-auto sm:max-w-xs"
          >
            {posts.map((p) => (
              <option key={p.id} value={p.id}>
                {p.author_company_name}: {p.title}
              </option>
            ))}
          </select>

          <div className="flex items-center gap-1.5 bg-white border border-slate-200 rounded-lg px-2.5 py-1.5 text-xs">
            <span className="text-slate-500">Threshold</span>
            <input
              type="number"
              step="0.05"
              min="0.1"
              max="0.99"
              value={threshold}
              onChange={(e) => setThreshold(parseFloat(e.target.value) || 0.75)}
              className="w-14 text-right font-mono focus:outline-none"
            />
          </div>

          <div className="flex items-center gap-1.5 bg-white border border-slate-200 rounded-lg px-2.5 py-1.5 text-xs">
            <span className="text-slate-500">Max</span>
            <input
              type="number"
              min="1"
              max="20"
              value={maxNotifs}
              onChange={(e) => setMaxNotifs(parseInt(e.target.value, 10) || 5)}
              className="w-10 text-right font-mono focus:outline-none"
            />
          </div>

          <button
            onClick={handleReEvaluate}
            disabled={loading || !selectedPostId}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-indigo-600 text-white text-sm font-medium hover:bg-indigo-700 disabled:opacity-50"
          >
            <Play className="w-3.5 h-3.5" />
            {loading ? 'Evaluating...' : 'Re-Evaluate'}
          </button>
        </div>
      </div>

      {!summary ? (
        <div className="bg-white rounded-xl border border-slate-200 p-8 text-center text-sm text-slate-500">
          Select a post to inspect its routing pipeline.
        </div>
      ) : (
        <>
          {/* Incoming Post Card */}
          <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
            <div className="flex items-center justify-between gap-2">
              <div className="text-xs font-semibold uppercase tracking-wider text-indigo-600">
                Incoming Post · Published by {summary.author_company_name}
              </div>
              {summary.latency_ms > 0 && (
                <span className="text-xs font-mono text-slate-500">
                  Pipeline latency: {summary.latency_ms.toFixed(2)} ms
                </span>
              )}
            </div>
            <h2 className="text-lg font-semibold text-slate-900 mt-1">{summary.post_title}</h2>
            <p className="text-sm text-slate-700 mt-1">{summary.post_content}</p>
          </div>

          {/* 6-Step Visual Pipeline */}
          <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-3">
            {stages.map((st, i) => {
              const Icon = st.icon;
              return (
                <div
                  key={st.step}
                  className="bg-white rounded-xl border border-slate-200 p-3.5 shadow-sm relative"
                >
                  <div className="flex items-center justify-between text-xs text-slate-500">
                    <Icon className="w-4 h-4 text-indigo-600" />
                    {i < stages.length - 1 && (
                      <ArrowRight className="w-3.5 h-3.5 text-slate-300 hidden lg:block" />
                    )}
                  </div>
                  <div className="mt-2 text-[11px] font-medium text-slate-500">{st.step}</div>
                  <div className="text-base font-semibold text-slate-900 mt-0.5">{st.metric}</div>
                  <div className="text-[11px] text-slate-500 truncate">{st.sub}</div>
                </div>
              );
            })}
          </div>

          {/* Stage A Filter Breakdown */}
          <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm flex flex-wrap items-center gap-3 text-xs">
            <span className="font-semibold text-slate-700">Stage A SQL Filter Breakdown:</span>
            {Object.entries(summary.stage_a_filter_breakdown).map(([reason, count]) => (
              <span
                key={reason}
                className="px-2.5 py-1 rounded-full bg-slate-100 text-slate-700 font-mono"
              >
                {reason}: {count}
              </span>
            ))}
          </div>

          {/* Candidate Evaluation Table */}
          <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
            <div className="px-5 py-4 border-b border-slate-200 flex items-center justify-between">
              <h3 className="text-sm font-semibold text-slate-900">
                Candidate Scoring & Decision Explanations ({summary.candidates.length})
              </h3>
              <span className="text-xs text-slate-500">
                {summary.final_selected_count === 0
                  ? 'No candidates met threshold — empty notification list returned.'
                  : `${summary.final_selected_count} selected for webhook delivery`}
              </span>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="bg-slate-50 text-xs uppercase text-slate-500 border-b border-slate-200">
                  <tr>
                    <th className="px-4 py-3">Agent</th>
                    <th className="px-3 py-3 text-right">Dense Vector</th>
                    <th className="px-3 py-3 text-right">Lexical</th>
                    <th className="px-3 py-3 text-right">Reranker</th>
                    <th className="px-3 py-3 text-right">Pref Adj</th>
                    <th className="px-3 py-3 text-right">Final Score</th>
                    <th className="px-3 py-3">Decision</th>
                    <th className="px-4 py-3">Explanation</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {summary.candidates.map((c) => (
                    <tr
                      key={`${c.target_agent_id}-${c.stage_reached}`}
                      className={c.status === 'selected' ? 'bg-emerald-50/30' : ''}
                    >
                      <td className="px-4 py-3 whitespace-nowrap">
                        <div className="font-medium text-slate-900">{c.target_company_name}</div>
                        <div className="text-xs text-slate-500">{c.target_industry}</div>
                      </td>
                      <td className="px-3 py-3 text-right font-mono text-xs">
                        {c.vector_score.toFixed(3)}
                      </td>
                      <td className="px-3 py-3 text-right font-mono text-xs">
                        {c.lexical_score.toFixed(3)}
                      </td>
                      <td className="px-3 py-3 text-right font-mono text-xs">
                        {c.rerank_score.toFixed(3)}
                      </td>
                      <td className="px-3 py-3 text-right font-mono text-xs text-indigo-600">
                        {c.preference_adjustment >= 0
                          ? `+${c.preference_adjustment.toFixed(3)}`
                          : c.preference_adjustment.toFixed(3)}
                      </td>
                      <td className="px-3 py-3 text-right font-mono text-xs font-semibold">
                        <span
                          className={
                            c.status === 'selected' ? 'text-emerald-700' : 'text-slate-700'
                          }
                        >
                          {c.final_score.toFixed(3)}
                        </span>
                      </td>
                      <td className="px-3 py-3 whitespace-nowrap">
                        <StatusBadge status={c.status} />
                      </td>
                      <td className="px-4 py-3 text-xs text-slate-600 max-w-md">
                        <div className="flex items-start gap-1.5">
                          {c.status === 'selected' ? (
                            <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600 shrink-0 mt-0.5" />
                          ) : (
                            <XCircle className="w-3.5 h-3.5 text-slate-400 shrink-0 mt-0.5" />
                          )}
                          <span>{c.explanation}</span>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          {/* Delivery Results */}
          <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
            <h3 className="text-sm font-semibold text-slate-900 mb-3">
              Notification Delivery Results ({summary.deliveries.length})
            </h3>
            {summary.deliveries.length === 0 ? (
              <p className="text-xs text-slate-500">
                No notifications dispatched for this post.
              </p>
            ) : (
              <div className="space-y-2">
                {summary.deliveries.map((d) => (
                  <div
                    key={d.id}
                    className="flex flex-wrap items-center justify-between gap-3 p-3 rounded-lg bg-slate-50 border border-slate-200 text-xs"
                  >
                    <div>
                      <span className="font-semibold text-slate-900">{d.target_company_name}</span>
                      <span className="ml-2 font-mono text-slate-500">{d.target_webhook_url}</span>
                    </div>
                    <div className="flex items-center gap-3">
                      <span className="font-mono text-slate-600">
                        HTTP {d.response_code ?? '—'} · {d.attempts} attempt(s)
                      </span>
                      <StatusBadge status={d.delivery_status} />
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </>
      )}
    </div>
  );
};
