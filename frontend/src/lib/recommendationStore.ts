/// Session persistence for recommendation results between pages.
///
/// Stored in sessionStorage so results survive a page refresh but are
/// cleared when the tab closes. The eligibility/match-score data is always
/// re-fetched from the backend via POST /api/recommendations; this store only
/// carries the response between the profile page and the results page.

import type { Profile, RecommendationResponse } from "../types";

const RECOMMENDATIONS_KEY = "eduguide.recommendations";
const PROFILE_KEY = "eduguide.profile";

export function storeRecommendations(response: RecommendationResponse): void {
  sessionStorage.setItem(RECOMMENDATIONS_KEY, JSON.stringify(response));
}

export function loadRecommendations(): RecommendationResponse | null {
  const raw = sessionStorage.getItem(RECOMMENDATIONS_KEY);
  if (!raw) return null;
  try {
    return JSON.parse(raw) as RecommendationResponse;
  } catch {
    return null;
  }
}

export function storeProfile(profile: Partial<Profile>): void {
  sessionStorage.setItem(PROFILE_KEY, JSON.stringify(profile));
}

export function loadProfile(): Partial<Profile> | null {
  const raw = sessionStorage.getItem(PROFILE_KEY);
  if (!raw) return null;
  try {
    return JSON.parse(raw) as Partial<Profile>;
  } catch {
    return null;
  }
}

export function clearRecommendations(): void {
  sessionStorage.removeItem(RECOMMENDATIONS_KEY);
  sessionStorage.removeItem(PROFILE_KEY);
}