/// API client for Phase 7: tracking + notifications.

import api from "./api";
import type {
  NotificationList,
  NotificationPreferences,
  NotificationPreferencesUpdate,
  NotificationUnread,
  TrackedOpportunityList,
  TrackingUpdate,
} from "../types";

const TRACKING_PATH = "/api/my-opportunities";
const NOTIFICATIONS_PATH = "/api/notifications";

export async function listMyOpportunities(
  userId: number,
  params: { status?: string; tracking_only?: boolean } = {}
): Promise<TrackedOpportunityList> {
  const { data } = await api.get<TrackedOpportunityList>(TRACKING_PATH, {
    params: { user_id: userId, ...params },
  });
  return data;
}

export async function myDashboard(userId: number): Promise<TrackedOpportunityList> {
  const { data } = await api.get<TrackedOpportunityList>(
    `${TRACKING_PATH}/dashboard`,
    { params: { user_id: userId } }
  );
  return data;
}

export async function saveOpportunity(
  userId: number,
  opportunityId: number
): Promise<TrackingUpdate> {
  const { data } = await api.post<TrackingUpdate>(
    `${TRACKING_PATH}/${opportunityId}/save`,
    null,
    { params: { user_id: userId } }
  );
  return data;
}

export async function unsaveOpportunity(
  userId: number,
  opportunityId: number
): Promise<TrackingUpdate> {
  const { data } = await api.delete<TrackingUpdate>(
    `${TRACKING_PATH}/${opportunityId}/save`,
    { params: { user_id: userId } }
  );
  return data;
}

export async function trackOpportunity(
  userId: number,
  opportunityId: number,
  enabled: boolean
): Promise<TrackingUpdate> {
  const { data } = await api.post<TrackingUpdate>(
    `${TRACKING_PATH}/${opportunityId}/track`,
    null,
    { params: { user_id: userId, enabled } }
  );
  return data;
}

export async function setOpportunityStatus(
  userId: number,
  opportunityId: number,
  status: string
): Promise<TrackingUpdate> {
  const { data } = await api.put<TrackingUpdate>(
    `${TRACKING_PATH}/${opportunityId}/status`,
    { status },
    { params: { user_id: userId } }
  );
  return data;
}

export async function listNotifications(
  userId: number,
  options: { unread_only?: boolean; limit?: number } = {}
): Promise<NotificationList> {
  const { data } = await api.get<NotificationList>(NOTIFICATIONS_PATH, {
    params: { user_id: userId, ...options },
  });
  return data;
}

export async function unreadCount(userId: number): Promise<number> {
  const { data } = await api.get<NotificationUnread>(
    `${NOTIFICATIONS_PATH}/unread-count`,
    { params: { user_id: userId } }
  );
  return data.unread;
}

export async function markRead(
  userId: number,
  notificationId: number
): Promise<TrackingUpdate> {
  const { data } = await api.post<TrackingUpdate>(
    `${NOTIFICATIONS_PATH}/${notificationId}/read`,
    null,
    { params: { user_id: userId } }
  );
  return data;
}

export async function markUnread(
  userId: number,
  notificationId: number
): Promise<TrackingUpdate> {
  const { data } = await api.post<TrackingUpdate>(
    `${NOTIFICATIONS_PATH}/${notificationId}/unread`,
    null,
    { params: { user_id: userId } }
  );
  return data;
}

export async function markClicked(
  userId: number,
  notificationId: number
): Promise<TrackingUpdate> {
  const { data } = await api.post<TrackingUpdate>(
    `${NOTIFICATIONS_PATH}/${notificationId}/clicked`,
    null,
    { params: { user_id: userId } }
  );
  return data;
}

export async function markAllRead(userId: number): Promise<number> {
  const { data } = await api.post<{ marked: number }>(
    `${NOTIFICATIONS_PATH}/read-all`,
    null,
    { params: { user_id: userId } }
  );
  return data.marked;
}

export async function getNotificationPreferences(
  userId: number
): Promise<NotificationPreferences> {
  const { data } = await api.get<NotificationPreferences>(
    "/api/notification-preferences",
    { params: { user_id: userId } }
  );
  return data;
}

export async function updateNotificationPreferences(
  userId: number,
  prefs: NotificationPreferencesUpdate
): Promise<NotificationPreferences> {
  const { data } = await api.put<NotificationPreferences>(
    "/api/notification-preferences",
    prefs,
    { params: { user_id: userId } }
  );
  return data;
}