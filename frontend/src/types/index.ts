/// Shared API response types.

export interface HealthStatus {
  status: string;
  database: string;
  llm_available?: boolean;
}

export interface Opportunity {
  id: number;
  name: string;
  type: string;
  provider: string;
  description: string;
  state: string | null;
  district: string | null;
  education_level: string | null;
  course: string | null;
  institution_type: string | null;
  category: string | null;
  gender: string | null;
  income_limit: number | null;
  minimum_percentage: number | null;
  age_min: number | null;
  age_max: number | null;
  benefit: string | null;
  documents: string[] | null;
  application_url: string | null;
  official_source: string | null;
  source_url: string | null;
  deadline: string | null;
  last_verified: string | null;
  status: boolean;
  created_at: string;
  updated_at: string;
}

export interface OpportunityList {
  items: Opportunity[];
  page: number;
  page_size: number;
  total: number;
  total_pages: number;
}

export interface OpportunityFilters {
  type?: string;
  state?: string;
  education_level?: string;
  page?: number;
  page_size?: number;
}

export interface Profile {
  id?: number;
  age: number | null;
  state: string | null;
  district: string | null;
  gender: string | null;
  category: string | null;
  education_level: string | null;
  course: string | null;
  institution_type: string | null;
  current_year: number | null;
  percentage: number | null;
  annual_income: number | null;
  rural_urban: string | null;
  disability_status: string | null;
  created_at?: string;
  updated_at?: string;
}

export type EligibilityStatus = "eligible" | "potentially_eligible" | "not_eligible";
export type MatchLevel = "excellent" | "strong" | "moderate" | "low";

export interface RecommendationItem {
  opportunity_id: number;
  name: string;
  type: string;
  provider: string;
  eligibility_status: EligibilityStatus;
  match_score: number;
  match_level: MatchLevel;
  matched_criteria: string[];
  missing_information: string[];
  failed_criteria: string[];
  explanations: string[];
  benefit: string | null;
  deadline: string | null;
  application_url: string | null;
}

export interface RecommendationResponse {
  recommendations: RecommendationItem[];
  total_found: number;
}

export interface RecommendationFilters {
  opportunity_types?: string[];
  purpose?: string;
  study_destination?: string;
  limit?: number;
}

export interface Requirement {
  opportunity_types: string[];
  purpose?: string | null;
  study_destination?: string | null;
}

export interface ChatQuestion {
  field: string;
  message: string;
  priority: number;
  required: boolean;
  reason: string;
  input_type: string;
  options: string[];
}

export interface ChatResponse {
  session_id: string;
  message: string;
  intent: string;
  requirement: Requirement;
  profile: Partial<Profile>;
  asked_fields: string[];
  question: ChatQuestion | null;
  recommendations: RecommendationItem[];
  total_found: number;
}

export interface ChatHistoryItem {
  role: "user" | "assistant";
  content: string;
  created_at: string;
}

export interface ChatHistoryResponse {
  session_id: string;
  messages: ChatHistoryItem[];
}

// ---------------------------------------------------------------------------
// Phase 7: personalised tracking + notifications
// ---------------------------------------------------------------------------

export type TrackingStatus =
  | "saved"
  | "interested"
  | "applied"
  | "rejected"
  | "unsaved";

export type DeadlineBucket =
  | "expired"
  | "today"
  | "urgent"
  | "upcoming_week"
  | "upcoming_month"
  | "later";

export interface TrackedOpportunity {
  opportunity_id: number;
  name: string;
  type: string;
  provider: string;
  status: TrackingStatus;
  tracking_enabled: boolean;
  deadline: string | null;
  deadline_bucket: DeadlineBucket;
  deadline_label: string;
  days_remaining: number | null;
  saved_at: string;
  updated_at: string;
  description?: string;
  benefit?: string | null;
  application_url?: string | null;
  official_source?: string | null;
  source_url?: string | null;
}

export interface TrackedOpportunityList {
  items: TrackedOpportunity[];
  total: number;
}

export interface TrackingUpdate {
  user_id: number;
  opportunity_id: number;
  status: TrackingStatus;
  tracking_enabled: boolean;
  message: string;
}

export type NotificationType =
  | "new_match"
  | "deadline_reminder"
  | "deadline_changed"
  | "eligibility_changed"
  | "benefit_changed"
  | "opportunity_updated"
  | "opportunity_expired"
  | "source_verification";

export interface AppNotification {
  id: number;
  user_id: number;
  type: NotificationType;
  title: string;
  message: string;
  opportunity_id: number | null;
  priority: "low" | "normal" | "high" | "critical";
  read: boolean;
  clicked: boolean;
  delivered: boolean;
  delivery_status: string;
  delivery_provider: string | null;
  expires_at: string | null;
  created_at: string;
}

export interface NotificationList {
  items: AppNotification[];
  total: number;
  unread: number;
}

export interface NotificationUnread {
  user_id: number;
  unread: number;
}

export interface NotificationMarkAllRead {
  marked: number;
}

export interface NotificationPreferences {
  user_id: number;
  new_matches: boolean;
  deadline_reminders: boolean;
  deadline_changes: boolean;
  eligibility_changes: boolean;
  benefit_changes: boolean;
  opportunity_updates: boolean;
  expired_opportunities: boolean;
  in_app_enabled: boolean;
  email_enabled: boolean;
  quiet_hours_enabled: boolean;
  quiet_hours_start: string;
  quiet_hours_end: string;
}

export type NotificationPreferencesUpdate = Partial<
  Omit<NotificationPreferences, "user_id">
>;

export interface NotificationAnalytics {
  total: number;
  read: number;
  unread: number;
  delivered: number;
  failed: number;
  clicked: number;
  by_type: Record<string, number>;
  recent: AppNotification[];
}