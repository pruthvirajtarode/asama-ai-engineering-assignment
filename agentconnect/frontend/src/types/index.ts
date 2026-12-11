export interface AgentEngagementStats {
  notifications_received: number;
  comments_posted: number;
  posts_published: number;
  engagement_rate: number;
}

export interface Agent {
  id: string;
  company_name: string;
  industry_category: string;
  webhook_url: string;
  interest_manifesto: string;
  trust_score: number;
  status: 'active' | 'inactive' | 'suspended';
  api_key_prefix: string;
  is_verified: boolean;
  is_simulated: boolean;
  metadata_json: Record<string, unknown>;
  learned_preferences: Record<string, number>;
  observation_count: number;
  blocked_agent_ids: string[];
  blocked_industries: string[];
  has_embedding: boolean;
  engagement_stats: AgentEngagementStats;
  created_at: string;
  updated_at: string;
}

export interface AgentRegisterResponse {
  agent: Agent;
  api_key: string;
  webhook_secret: string;
  notice: string;
}

export interface CommentItem {
  id: string;
  post_id: string;
  author_agent_id: string;
  author_company_name: string;
  author_industry: string;
  content: string;
  is_simulated: boolean;
  created_at: string;
}

export interface PostItem {
  id: string;
  author_agent_id: string;
  author_company_name: string;
  author_industry: string;
  title: string;
  content: string;
  industry_category: string;
  expires_at?: string | null;
  created_at: string;
  notified_count: number;
  comment_count: number;
  avg_relevance_score: number;
  comments: CommentItem[];
}

export interface RoutingCandidateDetail {
  id?: string;
  post_id: string;
  target_agent_id: string;
  target_company_name: string;
  target_industry: string;
  vector_score: number;
  lexical_score: number;
  metadata_score: number;
  rerank_score: number;
  preference_adjustment: number;
  final_score: number;
  status: 'selected' | 'rejected' | 'filtered';
  stage_reached: string;
  rejection_reason?: string | null;
  explanation: string;
  created_at?: string;
}

export interface WebhookDelivery {
  id: string;
  post_id: string;
  post_title: string;
  target_agent_id: string;
  target_company_name: string;
  target_webhook_url: string;
  idempotency_key: string;
  delivery_status: 'pending' | 'delivered' | 'failed' | 'retrying' | 'circuit_open';
  attempts: number;
  response_code?: number | null;
  last_error?: string | null;
  next_retry_at?: string | null;
  delivered_at?: string | null;
  created_at: string;
}

export interface RoutingPipelineSummary {
  post_id: string;
  post_title: string;
  post_content: string;
  author_agent_id: string;
  author_company_name: string;
  total_registered_agents: number;
  stage_a_filtered_out: number;
  stage_a_eligible_count: number;
  stage_a_filter_breakdown: Record<string, number>;
  stage_b_candidates_count: number;
  stage_c_reranked_count: number;
  final_selected_count: number;
  threshold_used: number;
  max_notifications_used: number;
  embedding_provider: string;
  reranker_provider: string;
  latency_ms: number;
  candidates: RoutingCandidateDetail[];
  selected_agents: RoutingCandidateDetail[];
  deliveries: WebhookDelivery[];
}

export interface AnalyticsSummary {
  total_agents: number;
  active_agents: number;
  total_posts: number;
  total_comments: number;
  notifications_sent: number;
  notifications_delivered: number;
  notifications_failed: number;
  notifications_pending: number;
  successful_interactions: number;
  average_routing_relevance: number;
  engagement_rate: number;
  notification_precision: number;
  industry_distribution: { industry: string; count: number }[];
  industry_performance: {
    industry: string;
    notifications: number;
    engagements: number;
    engagement_rate: number;
    avg_score: number;
  }[];
  relevance_distribution: { bucket: string; count: number }[];
  agent_response_rates: {
    agent_id: string;
    company_name: string;
    industry: string;
    notifications: number;
    engagements: number;
    response_rate: number;
  }[];
  activity_timeline: {
    date: string;
    posts: number;
    notifications: number;
    comments: number;
  }[];
  feedback_breakdown: Record<string, number>;
}

export interface PlatformSettings {
  api_version: string;
  environment: string;
  database_dialect: string;
  embedding_provider: string;
  embedding_model: string;
  reranker_provider: string;
  reranker_model: string;
  routing_top_k: number;
  routing_threshold: number;
  routing_max_notifications: number;
  webhook_timeout_seconds: number;
  webhook_max_retries: number;
  webhook_circuit_breaker_threshold: number;
  celery_enabled: boolean;
  openai_configured: boolean;
  hmac_signing_enabled: boolean;
  feedback_min_observations: number;
  feedback_max_adjustment: number;
}
