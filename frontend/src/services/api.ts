import axios from "axios";
import type {
  HealthStatus,
  Opportunity,
  OpportunityFilters,
  OpportunityList,
  Profile,
  RecommendationFilters,
  RecommendationResponse,
} from "../types";

const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL ?? "",
  headers: {
    "Content-Type": "application/json",
  },
});

export default api;

export async function getHealth(): Promise<HealthStatus> {
  const { data } = await api.get<HealthStatus>("/api/health");
  return data;
}

export async function getOpportunities(
  filters: OpportunityFilters = {}
): Promise<OpportunityList> {
  const { data } = await api.get<OpportunityList>("/api/opportunities", {
    params: filters,
  });
  return data;
}

export async function getOpportunity(id: number | string): Promise<Opportunity> {
  const { data } = await api.get<Opportunity>(`/api/opportunities/${id}`);
  return data;
}

export async function createProfile(profile: Partial<Profile>): Promise<Profile> {
  const { data } = await api.post<Profile>("/api/profiles", profile);
  return data;
}

export async function getProfile(id: number | string): Promise<Profile> {
  const { data } = await api.get<Profile>(`/api/profiles/${id}`);
  return data;
}

export async function updateProfile(
  id: number | string,
  profile: Partial<Profile>
): Promise<Profile> {
  const { data } = await api.put<Profile>(`/api/profiles/${id}`, profile);
  return data;
}

export async function getRecommendations(
  profile: Partial<Profile>,
  filters: RecommendationFilters = {}
): Promise<RecommendationResponse> {
  const { data } = await api.post<RecommendationResponse>(
    "/api/recommendations",
    profile,
    { params: filters }
  );
  return data;
}