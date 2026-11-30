import { api } from "./client";

export type EventName =
  | "registration_started" | "registration_completed" | "login_completed"
  | "news_feed_viewed" | "news_card_clicked" | "news_detail_viewed" | "ai_analysis_viewed"
  | "ai_analysis_expanded" | "source_link_clicked" | "quote_viewed" | "search_performed"
  | "filter_applied" | "chat_started" | "chat_message_sent" | "chat_response_completed"
  | "chat_response_failed" | "feedback_submitted" | "experiment_exposed" | "research_task_started"
  | "research_task_completed";

export type FunnelStep = { step: string; users: number; conversion_from_previous: number | null };
export type AnalyticsOverview = {
  period_start: string; period_end: string; active_users: number; sessions: number;
  new_registrations: number; activated_users: number; activation_rate: number | null;
  ai_analysis_views: number; ai_success_rate: number | null; funnel: FunnelStep[]; note: string;
  feedback_responses: number; feedback_useful_rate: number | null; factual_error_reports: number;
  research_started: number; research_completed: number;
  experiment_variants: { variant: string; started: number; completed: number; median_seconds: number | null; accuracy: number | null }[];
};

export function getAnalyticsOverview(days: number) {
  return api.get<AnalyticsOverview>("/admin/product-analytics/overview", { params: { days } }).then((r) => r.data);
}

export function sendAnalyticsEvent(event: Record<string, unknown>) {
  return api.post("/analytics/events", event, { timeout: 3_000 });
}

export type ResearchStart = {
  experiment_id: string; variant: "control" | "treatment"; session_id: string;
  task_id: string; material: string; question: string; options: { id: string; label: string }[];
  analysis: string | null;
};

export type ResearchConsent = { deletion_token: string; expires_at: string; granted_at: string };

export function grantAiSummaryResearchConsent(anonymous_id: string) {
  return api.post<ResearchConsent>("/research/ai-summary/consent", { anonymous_id }).then((r) => r.data);
}

export function startAiSummaryResearch(news_slug: string, anonymous_id: string) {
  return api.post<ResearchStart>("/research/ai-summary/start", { news_slug, anonymous_id }).then((r) => r.data);
}

export function completeAiSummaryResearch(sessionId: string, payload: {
  answer_option: string;
  usefulness_rating: number; anonymous_id: string;
}) {
  return api.post<{ saved: boolean }>(`/research/ai-summary/${encodeURIComponent(sessionId)}/complete`, payload);
}

export function withdrawAiSummaryResearch(anonymous_id: string, deletion_token: string) {
  return api.post<{ deleted: boolean }>("/research/ai-summary/withdraw", { anonymous_id, deletion_token })
    .then((r) => r.data);
}

export function saveAiFeedback(payload: { news_slug: string; useful: boolean; factual_error: boolean }) {
  return api.put<{ saved: boolean }>("/ai-feedback", payload);
}

export function deleteAiFeedback(newsSlug: string) {
  return api.delete<{ deleted: boolean }>(`/ai-feedback/${encodeURIComponent(newsSlug)}`);
}

export type SampleSizeRequest = {
  metric_type: "continuous" | "binary";
  alpha: number;
  power: number;
  allocation_ratio: number;
  baseline?: number;
  expected?: number;
  std_dev?: number;
  absolute_mde?: number;
  daily_traffic?: number;
};

export type SampleSizeResult = {
  control: number; treatment: number; total: number; estimated_days: number | null; method: string; warning: string;
};

export function calculateSampleSize(payload: SampleSizeRequest) {
  return api.post<SampleSizeResult>("/admin/product-analytics/sample-size", payload).then((r) => r.data);
}
