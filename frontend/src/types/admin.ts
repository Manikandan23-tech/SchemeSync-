export interface SourceRegistry {
  id: number;
  name: string;
  base_url: string;
  source_type: string;
  organization: string | null;
  country: string | null;
  state: string | null;
  allowed_paths: string[];
  sitemap_url: string | null;
  rss_url: string | null;
  trust_level: number;
  allowed: boolean;
  monitoring_enabled: boolean;
  crawl_frequency_hours: number;
  last_checked: string | null;
  last_successful_check: string | null;
  last_error: string | null;
  error_count: number;
  docs_discovered: number;
  docs_changed: number;
  response_time_ms: number | null;
  health: "healthy" | "degraded" | "failing";
}

export interface SourceCreate {
  name: string;
  base_url: string;
  source_type?: string;
  organization?: string;
  country?: string;
  state?: string;
  allowed_paths?: string[];
  sitemap_url?: string;
  rss_url?: string;
  trust_level?: number;
  crawl_frequency_hours?: number;
}

export interface Discovery {
  id: number;
  source_id: number | null;
  status: string;
  title: string;
  source_url: string;
  fetched_at: string | null;
  extracted_data: Record<string, unknown>;
  validation_errors: Record<string, unknown>;
  duplicate_of: number | null;
  confidence: number | null;
  version: number;
  created_at: string;
  updated_at: string;
}

export interface DiscoveryDetail extends Discovery {
  changes: Array<{
    id: number;
    field_name: string | null;
    old_value: string | null;
    new_value: string | null;
    status: string;
    confidence: number | null;
  }>;
}

export interface Change {
  id: number;
  opportunity_id: number;
  discovery_id: number | null;
  change_type: string;
  field_name: string | null;
  old_value: string | null;
  new_value: string | null;
  confidence: number | null;
  status: string;
  detected_at: string;
}

export interface AuditEntry {
  id: number;
  admin_id: string | null;
  action: string;
  opportunity_id: number | null;
  discovery_id: number | null;
  source_id: number | null;
  change_id: number | null;
  details: Record<string, unknown>;
  created_at: string;
}

export interface AdminSummary {
  sources: { total: number; monitored: number; failing: number };
  discoveries: { pending: number; review_required: number; duplicate_review: number };
  changes: { pending_review: number };
  opportunities: { published: number; expired: number };
}