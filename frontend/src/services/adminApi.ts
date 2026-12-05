import api from "./api";
import type {
  AdminSummary,
  AuditEntry,
  Change,
  Discovery,
  DiscoveryDetail,
  SourceCreate,
  SourceRegistry,
} from "../types/admin";

const KEY_STORAGE = "eduguide_admin_key";

export function getAdminKey(): string {
  return localStorage.getItem(KEY_STORAGE) ?? "";
}

export function setAdminKey(key: string): void {
  localStorage.setItem(KEY_STORAGE, key.trim());
}

export function clearAdminKey(): void {
  localStorage.removeItem(KEY_STORAGE);
}

function headers() {
  return { "X-Admin-Key": getAdminKey() };
}

export async function getSources(): Promise<SourceRegistry[]> {
  const { data } = await api.get<{ sources: SourceRegistry[] }>(
    "/api/admin/sources",
    { headers: headers() }
  );
  return data.sources;
}

export async function createSource(
  payload: SourceCreate
): Promise<SourceRegistry> {
  const { data } = await api.post<SourceRegistry>("/api/admin/sources", payload, {
    headers: headers(),
  });
  return data;
}

export async function updateSource(
  id: number,
  payload: Partial<SourceCreate> & { allowed?: boolean; monitoring_enabled?: boolean }
): Promise<SourceRegistry> {
  const { data } = await api.put<SourceRegistry>(
    `/api/admin/sources/${id}`,
    payload,
    { headers: headers() }
  );
  return data;
}

export async function toggleMonitoring(
  id: number,
  enabled: boolean
): Promise<{ monitoring_enabled: boolean }> {
  const { data } = await api.post(
    `/api/admin/sources/${id}/monitor?enabled=${enabled}`,
    null,
    { headers: headers() }
  );
  return data;
}

export async function checkSource(
  id: number
): Promise<Record<string, unknown>> {
  const { data } = await api.post(`/api/admin/sources/${id}/check`, null, {
    headers: headers(),
  });
  return data;
}

export async function getDiscoveries(
  status?: string
): Promise<{ discoveries: Discovery[]; total: number }> {
  const { data } = await api.get("/api/admin/discoveries", {
    params: status ? { status } : {},
    headers: headers(),
  });
  return data;
}

export async function getDiscovery(id: number): Promise<DiscoveryDetail> {
  const { data } = await api.get<DiscoveryDetail>(
    `/api/admin/discoveries/${id}`,
    { headers: headers() }
  );
  return data;
}

export async function approveDiscovery(id: number): Promise<Record<string, unknown>> {
  const { data } = await api.post(`/api/admin/discoveries/${id}/approve`, null, {
    headers: headers(),
  });
  return data;
}

export async function rejectDiscovery(id: number): Promise<Record<string, unknown>> {
  const { data } = await api.post(`/api/admin/discoveries/${id}/reject`, null, {
    headers: headers(),
  });
  return data;
}

export async function reprocessDiscovery(id: number): Promise<Record<string, unknown>> {
  const { data } = await api.post(`/api/admin/discoveries/${id}/reprocess`, null, {
    headers: headers(),
  });
  return data;
}

export async function getChanges(status?: string): Promise<{ changes: Change[]; total: number }> {
  const { data } = await api.get("/api/admin/changes", {
    params: status ? { status } : {},
    headers: headers(),
  });
  return data;
}

export async function approveChange(id: number): Promise<Record<string, unknown>> {
  const { data } = await api.post(`/api/admin/changes/${id}/approve`, null, {
    headers: headers(),
  });
  return data;
}

export async function rejectChange(id: number): Promise<Record<string, unknown>> {
  const { data } = await api.post(`/api/admin/changes/${id}/reject`, null, {
    headers: headers(),
  });
  return data;
}

export async function getAuditLog(): Promise<AuditEntry[]> {
  const { data } = await api.get<{ logs: AuditEntry[] }>("/api/admin/audit-log", {
    headers: headers(),
  });
  return data.logs;
}

export async function getSummary(): Promise<AdminSummary> {
  const { data } = await api.get<AdminSummary>("/api/admin/summary", {
    headers: headers(),
  });
  return data;
}

export function isForbidden(error: unknown): boolean {
  return (
    typeof error === "object" &&
    error !== null &&
    "response" in error &&
    (error as { response?: { status?: number } }).response?.status === 403
  );
}