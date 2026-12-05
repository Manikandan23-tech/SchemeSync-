/// Notification centre: full list + preferences (Phase 7).

import { useCallback, useEffect, useState } from "react";
import Header from "../components/Header";
import NotificationItem from "../components/notifications/NotificationItem";
import NotificationPreferencesPanel from "../components/notifications/NotificationPreferencesPanel";
import type { AppNotification } from "../types";
import {
  listNotifications,
  markAllRead,
  markRead,
  markUnread,
} from "../services/personalizationApi";
import { getUserId } from "../lib/userStore";

export default function NotificationCenterPage() {
  const userId = getUserId();
  const [items, setItems] = useState<AppNotification[]>([]);
  const [unread, setUnread] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [showPreferences, setShowPreferences] = useState(true);

  const refresh = useCallback(async () => {
    if (!getUserId()) return;
    const id = getUserId() as number;
    const data = await listNotifications(id, { limit: 50 });
    setItems(data.items);
    setUnread(data.unread);
  }, []);

  useEffect(() => {
    setLoading(true);
    refresh()
      .catch(() => setError("Could not load notifications."))
      .finally(() => setLoading(false));
  }, [refresh]);

  async function handleRead(id: number) {
    if (!getUserId()) return;
    await markRead(getUserId() as number, id).catch(() => undefined);
    await refresh().catch(() => undefined);
  }

  async function handleUnread(id: number) {
    if (!getUserId()) return;
    await markUnread(getUserId() as number, id).catch(() => undefined);
    await refresh().catch(() => undefined);
  }

  async function handleAllRead() {
    if (!getUserId()) return;
    const marked = await markAllRead(getUserId() as number).catch(() => 0);
    if (marked > 0) await refresh().catch(() => undefined);
  }

  return (
    <div className="min-h-screen bg-slate-50">
      <Header />
      <main className="mx-auto max-w-3xl px-4 py-8">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-2xl font-bold text-slate-900">Notifications</h1>
            <p className="mt-1 text-sm text-slate-600">
              {unread > 0 ? `${unread} unread` : "You're all caught up."}
            </p>
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => setShowPreferences((prev) => !prev)}
              className="rounded-md border border-slate-300 bg-white px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
            >
              Preferences
            </button>
            {unread > 0 && (
              <button
                type="button"
                onClick={handleAllRead}
                className="rounded-md bg-indigo-600 px-3 py-2 text-sm font-medium text-white hover:bg-indigo-700"
              >
                Mark all read
              </button>
            )}
          </div>
        </div>

        {showPreferences && userId && (
          <div className="mt-6">
            <NotificationPreferencesPanel userId={userId} />
          </div>
        )}

        <div className="mt-6 space-y-3">
          {loading ? (
            <p className="text-sm text-slate-500">Loading…</p>
          ) : error ? (
            <p className="text-sm text-red-600">{error}</p>
          ) : items.length === 0 ? (
            <div className="rounded-xl border border-dashed border-slate-300 bg-white px-4 py-12 text-center text-sm text-slate-400">
              No notifications yet. Save and track opportunities to start getting
              updates about deadlines and new matches.
            </div>
          ) : (
            items.map((item) => (
              <NotificationItem
                key={item.id}
                notification={item}
                onMarkRead={handleRead}
                onMarkUnread={handleUnread}
              />
            ))
          )}
        </div>
      </main>
    </div>
  );
}