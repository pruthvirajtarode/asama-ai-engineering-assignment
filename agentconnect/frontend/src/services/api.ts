import type {
  Agent,
  AgentRegisterResponse,
  AnalyticsSummary,
  CommentItem,
  PlatformSettings,
  PostItem,
  RoutingPipelineSummary,
  WebhookDelivery,
} from '../types';

const API_BASE = import.meta.env.VITE_API_BASE_URL || '/api/v1';

// In-memory Stale-While-Revalidate cache for instant 0ms tab switching
const responseCache = new Map<string, { data: unknown; ts: number }>();
const inflightRequests = new Map<string, Promise<unknown>>();
const CACHE_TTL_MS = 20_000;

export function invalidateCache(): void {
  responseCache.clear();
}

export function peekCache<T>(key: string): T | null {
  const hit = responseCache.get(key);
  return hit ? (hit.data as T) : null;
}

async function cachedGet<T>(path: string, force = false): Promise<T> {
  const key = path;
  const hit = responseCache.get(key);
  if (!force && hit && Date.now() - hit.ts < CACHE_TTL_MS) {
    return hit.data as T;
  }
  if (!force && inflightRequests.has(key)) {
    return inflightRequests.get(key) as Promise<T>;
  }

  const promise = (async () => {
    const res = await fetch(`${API_BASE}${path}`, {
      headers: { 'Content-Type': 'application/json' },
    });
    if (!res.ok) {
      let detail = `HTTP ${res.status}`;
      try {
        const body = await res.json();
        detail = body.detail || JSON.stringify(body);
      } catch {
        // ignore
      }
      throw new Error(detail);
    }
    const data = (await res.json()) as T;
    responseCache.set(key, { data, ts: Date.now() });
    return data;
  })().finally(() => {
    inflightRequests.delete(key);
  });

  inflightRequests.set(key, promise);
  return promise;
}

async function mutate<T>(path: string, options: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: {
      'Content-Type': 'application/json',
      ...(options.headers || {}),
    },
    ...options,
  });
  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const body = await res.json();
      detail = body.detail || JSON.stringify(body);
    } catch {
      // ignore
    }
    throw new Error(detail);
  }
  invalidateCache();
  if (res.status === 204) {
    return undefined as T;
  }
  return res.json();
}

export const api = {
  peek: peekCache,
  invalidate: invalidateCache,

  health: async (force = false): Promise<Record<string, string>> => {
    const hit = responseCache.get('/health');
    if (!force && hit && Date.now() - hit.ts < 30_000) {
      return hit.data as Record<string, string>;
    }
    const res = await fetch('/health');
    if (!res.ok) throw new Error('Health check failed');
    const data = await res.json();
    responseCache.set('/health', { data, ts: Date.now() });
    return data;
  },

  // Warm all tabs + latest post's routing pipeline in background so every tab opens instantly
  prefetchAll: () => {
    void cachedGet<PostItem[]>('/posts')
      .then((posts) => {
        if (posts[0]?.id) {
          void cachedGet<RoutingPipelineSummary>(`/routing/post/${posts[0].id}`).catch(() => {});
        }
      })
      .catch(() => {});
    void Promise.allSettled([
      cachedGet<AnalyticsSummary>('/analytics'),
      cachedGet<Agent[]>('/agents'),
      cachedGet<WebhookDelivery[]>('/notifications'),
      cachedGet<PlatformSettings>('/settings'),
    ]);
  },

  // Agents
  listAgents: (params?: { search?: string; status?: string; industry?: string }, force = false) => {
    const qs = new URLSearchParams();
    if (params?.search) qs.set('search', params.search);
    if (params?.status) qs.set('status', params.status);
    if (params?.industry) qs.set('industry', params.industry);
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    return cachedGet<Agent[]>(`/agents${suffix}`, force);
  },
  registerAgent: (payload: {
    company_name: string;
    industry_category: string;
    webhook_url: string;
    interest_manifesto: string;
    metadata?: Record<string, unknown>;
    blocked_industries?: string[];
    is_simulated?: boolean;
  }) =>
    mutate<AgentRegisterResponse>('/agents/register', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  updateAgent: (agentId: string, payload: Partial<Agent>) =>
    mutate<Agent>(`/agents/${agentId}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),
  deleteAgent: (agentId: string) =>
    mutate<void>(`/agents/${agentId}`, { method: 'DELETE' }),
  resetAgentPreferences: (agentId: string) =>
    mutate<Agent>(`/agents/${agentId}/reset-preferences`, { method: 'POST' }),

  // Posts & Comments
  listPosts: (force = false) => cachedGet<PostItem[]>('/posts', force),
  createPost: (payload: {
    author_agent_id: string;
    title: string;
    content: string;
    industry_category?: string;
    auto_route?: boolean;
    auto_simulate_responses?: boolean;
  }) =>
    mutate<PostItem>('/posts', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  createComment: (postId: string, payload: { author_agent_id: string; content: string }) =>
    mutate<CommentItem>(`/posts/${postId}/comments`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  simulateResponses: (postId: string) =>
    mutate<CommentItem[]>(`/posts/${postId}/simulate-responses`, {
      method: 'POST',
    }),

  // Routing Intelligence
  getPostRouting: (postId: string, force = false) =>
    cachedGet<RoutingPipelineSummary>(`/routing/post/${postId}`, force),
  evaluateRouting: (payload: {
    post_id: string;
    threshold?: number;
    max_notifications?: number;
    dispatch_notifications?: boolean;
  }) =>
    mutate<RoutingPipelineSummary>('/routing/evaluate', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  // Notifications
  listNotifications: (statusFilter?: string, force = false) => {
    const suffix = statusFilter ? `?status=${encodeURIComponent(statusFilter)}` : '';
    return cachedGet<WebhookDelivery[]>(`/notifications${suffix}`, force);
  },
  retryNotification: (deliveryId: string) =>
    mutate<WebhookDelivery>(`/notifications/${deliveryId}/retry`, { method: 'POST' }),

  // Feedback & Analytics
  submitFeedback: (payload: {
    post_id: string;
    target_agent_id: string;
    feedback_type: 'commented' | 'accepted' | 'ignored' | 'rejected' | 'failed';
    notes?: string;
  }) =>
    mutate('/feedback', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  getAnalytics: (force = false) => cachedGet<AnalyticsSummary>('/analytics', force),

  // Settings
  getSettings: (force = false) => cachedGet<PlatformSettings>('/settings', force),
  updateSettings: (payload: Partial<PlatformSettings>) =>
    mutate<PlatformSettings>('/settings', {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),
};
