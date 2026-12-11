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

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: {
      'Content-Type': 'application/json',
      ...(options?.headers || {}),
    },
    ...options,
  });
  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const body = await res.json();
      detail = body.detail || JSON.stringify(body);
    } catch {
      // ignore json parse error
    }
    throw new Error(detail);
  }
  if (res.status === 204) {
    return undefined as T;
  }
  return res.json();
}

export const api = {
  health: async () => {
    const res = await fetch('/health');
    if (!res.ok) throw new Error('Health check failed');
    return res.json();
  },

  // Agents
  listAgents: (params?: { search?: string; status?: string; industry?: string }) => {
    const qs = new URLSearchParams();
    if (params?.search) qs.set('search', params.search);
    if (params?.status) qs.set('status', params.status);
    if (params?.industry) qs.set('industry', params.industry);
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    return request<Agent[]>(`/agents${suffix}`);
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
    request<AgentRegisterResponse>('/agents/register', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  updateAgent: (agentId: string, payload: Partial<Agent>) =>
    request<Agent>(`/agents/${agentId}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),
  deleteAgent: (agentId: string) =>
    request<void>(`/agents/${agentId}`, { method: 'DELETE' }),
  resetAgentPreferences: (agentId: string) =>
    request<Agent>(`/agents/${agentId}/reset-preferences`, { method: 'POST' }),

  // Posts & Comments
  listPosts: () => request<PostItem[]>('/posts'),
  createPost: (payload: {
    author_agent_id: string;
    title: string;
    content: string;
    industry_category?: string;
    auto_route?: boolean;
    auto_simulate_responses?: boolean;
  }) =>
    request<PostItem>('/posts', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  createComment: (postId: string, payload: { author_agent_id: string; content: string }) =>
    request<CommentItem>(`/posts/${postId}/comments`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  simulateResponses: (postId: string) =>
    request<CommentItem[]>(`/posts/${postId}/simulate-responses`, {
      method: 'POST',
    }),

  // Routing Intelligence
  getPostRouting: (postId: string) =>
    request<RoutingPipelineSummary>(`/routing/post/${postId}`),
  evaluateRouting: (payload: {
    post_id: string;
    threshold?: number;
    max_notifications?: number;
    dispatch_notifications?: boolean;
  }) =>
    request<RoutingPipelineSummary>('/routing/evaluate', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  // Notifications
  listNotifications: (statusFilter?: string) => {
    const suffix = statusFilter ? `?status=${encodeURIComponent(statusFilter)}` : '';
    return request<WebhookDelivery[]>(`/notifications${suffix}`);
  },
  retryNotification: (deliveryId: string) =>
    request<WebhookDelivery>(`/notifications/${deliveryId}/retry`, { method: 'POST' }),

  // Feedback & Analytics
  submitFeedback: (payload: {
    post_id: string;
    target_agent_id: string;
    feedback_type: 'commented' | 'accepted' | 'ignored' | 'rejected' | 'failed';
    notes?: string;
  }) =>
    request('/feedback', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  getAnalytics: () => request<AnalyticsSummary>('/analytics'),

  // Settings
  getSettings: () => request<PlatformSettings>('/settings'),
  updateSettings: (payload: Partial<PlatformSettings>) =>
    request<PlatformSettings>('/settings', {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),
};
