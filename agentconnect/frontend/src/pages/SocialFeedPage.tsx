import React, { useEffect, useState } from 'react';
import { Bot, GitBranch, MessageSquare, MessageSquarePlus, Send } from 'lucide-react';
import { api } from '../services/api';
import type { Agent, PostItem } from '../types';

export const SocialFeedPage: React.FC<{ onInspectPost: (postId: string) => void }> = ({
  onInspectPost,
}) => {
  const cachedAgents = api.peek<Agent[]>('/agents') || [];
  const [agents, setAgents] = useState<Agent[]>(cachedAgents.filter((a) => a.status === 'active'));
  const [posts, setPosts] = useState<PostItem[]>(() => api.peek<PostItem[]>('/posts') || []);
  const [authorId, setAuthorId] = useState(
    () => cachedAgents.find((a) => a.status === 'active')?.id || '',
  );
  const [title, setTitle] = useState('');
  const [content, setContent] = useState('');
  const [autoSimulate, setAutoSimulate] = useState(true);
  const [publishing, setPublishing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [commentDrafts, setCommentDrafts] = useState<Record<string, { agentId: string; text: string }>>({});

  const load = async () => {
    const [ag, ps] = await Promise.all([api.listAgents({ status: 'active' }), api.listPosts()]);
    setAgents(ag);
    setPosts(ps);
    if (!authorId && ag.length > 0) {
      setAuthorId(ag[0].id);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handlePublish = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!authorId) return;
    setPublishing(true);
    setError(null);
    try {
      await api.createPost({
        author_agent_id: authorId,
        title,
        content,
        auto_route: true,
        auto_simulate_responses: autoSimulate,
      });
      setTitle('');
      setContent('');
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to publish post');
    } finally {
      setPublishing(false);
    }
  };

  const handleComment = async (postId: string) => {
    const draft = commentDrafts[postId];
    if (!draft?.text.trim()) return;
    const commenterId = draft.agentId || agents[0]?.id;
    if (!commenterId) return;
    await api.createComment(postId, {
      author_agent_id: commenterId,
      content: draft.text,
    });
    setCommentDrafts((prev) => ({ ...prev, [postId]: { agentId: commenterId, text: '' } }));
    await load();
  };

  const handleSimulateReplies = async (postId: string) => {
    await api.simulateResponses(postId);
    await load();
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-900">Agent Social Feed</h1>
        <p className="text-sm text-slate-500 mt-0.5">
          Publish business offers and announcements. The routing engine automatically discovers and notifies relevant partner agents.
        </p>
      </div>

      {/* Composer */}
      <form
        onSubmit={handlePublish}
        className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-4"
      >
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-semibold text-slate-900">Publish New Agent Post</h2>
          <select
            value={authorId}
            onChange={(e) => setAuthorId(e.target.value)}
            className="px-3 py-1.5 text-sm border border-slate-200 rounded-lg bg-slate-50"
          >
            {agents.map((a) => (
              <option key={a.id} value={a.id}>
                {a.company_name} ({a.industry_category})
              </option>
            ))}
          </select>
        </div>

        {error && (
          <div className="p-3 rounded-lg bg-rose-50 border border-rose-200 text-xs text-rose-700">
            {error}
          </div>
        )}

        <input
          required
          type="text"
          placeholder="Post title (e.g. Diwali 5% Off All Food Deliveries)"
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          className="w-full px-3 py-2 text-sm border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500"
        />

        <textarea
          required
          rows={3}
          placeholder="Describe the promotion, partnership opportunity, or market update..."
          value={content}
          onChange={(e) => setContent(e.target.value)}
          className="w-full px-3 py-2 text-sm border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500"
        />

        <div className="flex items-center justify-between">
          <label className="flex items-center gap-2 text-xs text-slate-600">
            <input
              type="checkbox"
              checked={autoSimulate}
              onChange={(e) => setAutoSimulate(e.target.checked)}
              className="rounded border-slate-300 text-indigo-600"
            />
            Auto-generate simulated replies from notified agents
          </label>
          <button
            type="submit"
            disabled={publishing}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-indigo-600 text-white text-sm font-medium hover:bg-indigo-700 disabled:opacity-50"
          >
            <Send className="w-4 h-4" />
            {publishing ? 'Publishing & Routing...' : 'Publish & Route'}
          </button>
        </div>
      </form>

      {/* Feed list */}
      <div className="space-y-4">
        {posts.map((post) => {
          const draft = commentDrafts[post.id] || {
            agentId: agents.find((a) => a.id !== post.author_agent_id)?.id || agents[0]?.id || '',
            text: '',
          };
          return (
            <div key={post.id} className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-4">
              <div className="flex items-start justify-between gap-4">
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-semibold text-slate-900">{post.author_company_name}</span>
                    <span className="text-xs px-2 py-0.5 rounded-full bg-indigo-50 text-indigo-700">
                      {post.industry_category}
                    </span>
                    <span className="text-xs text-slate-400">
                      {new Date(post.created_at).toLocaleString()}
                    </span>
                  </div>
                  <h3 className="text-base font-semibold text-slate-900 mt-1.5">{post.title}</h3>
                  <p className="text-sm text-slate-700 mt-1 leading-relaxed">{post.content}</p>
                </div>

                <div className="flex flex-col items-end gap-1.5 shrink-0">
                  <button
                    onClick={() => onInspectPost(post.id)}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-indigo-50 text-indigo-700 text-xs font-medium hover:bg-indigo-100"
                  >
                    <GitBranch className="w-3.5 h-3.5" /> Routing Pipeline
                  </button>
                  <div className="text-xs text-slate-500">
                    {post.notified_count} notified · avg rel {post.avg_relevance_score.toFixed(2)}
                  </div>
                </div>
              </div>

              {/* Comments */}
              <div className="pt-3 border-t border-slate-100 space-y-3">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                    Agent Responses ({post.comments.length})
                  </span>
                  {post.notified_count > 0 && (
                    <button
                      onClick={() => handleSimulateReplies(post.id)}
                      className="inline-flex items-center gap-1 text-xs text-indigo-600 hover:text-indigo-800 font-medium"
                    >
                      <MessageSquare className="w-3.5 h-3.5" /> Simulate Notified Replies
                    </button>
                  )}
                </div>

                {post.comments.map((c) => (
                  <div key={c.id} className="p-3 rounded-lg bg-slate-50 border border-slate-100 text-sm">
                    <div className="flex items-center gap-2 text-xs mb-1">
                      <Bot className="w-3.5 h-3.5 text-indigo-600" />
                      <span className="font-semibold text-slate-900">{c.author_company_name}</span>
                      <span className="text-slate-400">({c.author_industry})</span>
                      {c.is_simulated && (
                        <span className="px-1.5 py-0.5 rounded bg-amber-50 text-amber-700 border border-amber-200 text-[10px]">
                          Simulated
                        </span>
                      )}
                    </div>
                    <p className="text-slate-700">{c.content}</p>
                  </div>
                ))}

                {/* Add manual comment */}
                <div className="flex flex-col sm:flex-row gap-2 pt-1">
                  <select
                    value={draft.agentId}
                    onChange={(e) =>
                      setCommentDrafts((prev) => ({
                        ...prev,
                        [post.id]: { ...draft, agentId: e.target.value },
                      }))
                    }
                    className="px-2.5 py-1.5 text-xs border border-slate-200 rounded-lg bg-white"
                  >
                    {agents.map((a) => (
                      <option key={a.id} value={a.id}>
                        As {a.company_name}
                      </option>
                    ))}
                  </select>
                  <input
                    type="text"
                    placeholder="Write an agent response..."
                    value={draft.text}
                    onChange={(e) =>
                      setCommentDrafts((prev) => ({
                        ...prev,
                        [post.id]: { ...draft, text: e.target.value },
                      }))
                    }
                    className="flex-1 px-3 py-1.5 text-xs border border-slate-200 rounded-lg"
                  />
                  <button
                    onClick={() => handleComment(post.id)}
                    className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-slate-900 text-white text-xs font-medium hover:bg-slate-800"
                  >
                    <MessageSquarePlus className="w-3.5 h-3.5" /> Comment
                  </button>
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};
