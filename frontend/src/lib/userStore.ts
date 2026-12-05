/// Lightweight user identity for Phase 7 personalisation.
///
/// The backend identifies users by their ``profile_id`` (the only identity the
/// system has). This store keeps the current profile id in localStorage so
/// tracking / notification endpoints can scope to the signed-in user. The id
/// is populated when the chat returns a profile, or right after a full profile
/// is persisted from the profile form.

const USER_ID_KEY = "eduguide.userId";

export function getUserId(): number | null {
  const raw = localStorage.getItem(USER_ID_KEY);
  if (!raw) return null;
  const parsed = Number(raw);
  return Number.isInteger(parsed) && parsed > 0 ? parsed : null;
}

export function setUserId(userId: number | null): void {
  if (userId && Number.isInteger(userId) && userId > 0) {
    localStorage.setItem(USER_ID_KEY, String(userId));
  } else {
    localStorage.removeItem(USER_ID_KEY);
  }
}

export function clearUserId(): void {
  localStorage.removeItem(USER_ID_KEY);
}

export function requireUserId(): number | null {
  return getUserId();
}