/// Notification bell with unread badge + dropdown (Phase 7).

import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { listNotifications, markRead, markAllRead, unreadCount } from "../../services/personalizationApi";
import { getUserId } from "../../lib/userStore";
import type { AppNotification } from "../../types";

export default function NotificationBell() {
  const [open, setOpen] = useState(false);
  const [count, setCount] = useState<number | null>(null);
  const [items, setItems] = useState<AppNotification[]>([]);
  const userId = getUserId();
  const ref = useRef<HTMLDivElement>(null);

  async function refresh() {
    if (!getUserId()) return;
    const id = getUserId() as number;
    const [unread, list] = await Promise.all([
      unreadCount(id),
      listNotifications(id, { limit: 5 }),
    ]);
    setCount(unread);
    setItems(list.items);
  }

  useEffect(() => {
    if (!userId) return;
    refresh().catch(() => setCount(0));
  }, [userId]);

  useEffect(() => {
    function onClickOutside(event: MouseEvent) {
      if (ref.current && !ref.current.contains(event.target as Node)) {
        setOpen(false);
      }
    }
    document.addEventListener("mousedown", onClickOutside);
    return () => document.removeEventListener("mousedown", onClickOutside);
  }, []);

  if (!userId) return null;

  return (
    <div className="relative" ref={ref}>
      <button
        type="button"
        onClick={() => {
          setOpen((prev) => !prev);
          if (!open) refresh().catch(() => undefined);
        }}
        aria-label={count ? `Notifications (${count} unread)` : "Notifications, none unread"}
        aria-expanded={open}
        className="relative ml-1 flex h-9 w-9 items-center justify-center rounded-full border border-slate-200 bg-white text-slate-600 transition-colors hover:bg-slate-50"
      >
        <svg aria-hidden="true" className="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
          <path
            strokeLinecap="round"
            strokeLinejoin="round"
            d="M15 17h5l-1.405-1.405A2.032 2.032 0 0118 14.158V11a6.002 6.002 0 00-4-5.659V5a2 2 0 10-4 0v.341C7.67 6.165 6 8.388 6 11v3.159c0 .538-.214 1.055-.595 1.436L4 17h5m6 0v1a3 3 0 11-6 0v-1"
          />
        </svg>
        {count !== null && count > 0 && (
          <span className="absolute -right-1 -top-1 flex h-5 min-w-5 items-center justify-center rounded-full bg-red-600 px-1 text-[10px] font-bold text-white">
            {count > 99 ? "99+" : count}
          </span>
        )}
      </button>
      {open && (
        <div className="absolute right-0 z-30 mt-2 w-80 overflow-hidden rounded-xl border border-slate-200 bg-white shadow-lg">
          <div className="flex items-center justify-between border-b border-slate-100 px-4 py-2">
            <span className="text-sm font-semibold text-slate-900">Notifications</span>
            <div className="flex items-center gap-3">
              <button
                type="button"
                onClick={() => {
                  if (getUserId()) {
                    markAllRead(getUserId() as number)
                      .then(() => {
                        setCount(0);
                        setItems((prev) => prev.map((item) => ({ ...item, read: true })));
                      })
                      .catch(() => undefined);
                  }
                }}
                className="text-xs font-medium text-indigo-600 hover:underline"
              >
                Mark all read
              </button>
              <Link
                to="/notifications"
                onClick={() => setOpen(false)}
                className="text-xs font-medium text-indigo-600 hover:underline"
              >
                View all
              </Link>
            </div>
          </div>
          <div className="max-h-96 overflow-y-auto">
            {items.length === 0 ? (
              <p className="px-4 py-8 text-center text-sm text-slate-400">
                No notifications yet.
              </p>
            ) : (
              items.map((item) => (
                <div
                  key={item.id}
                  className={`flex cursor-pointer flex-col gap-1 border-b border-slate-50 px-4 py-3 hover:bg-slate-50 ${
                    item.read ? "" : "bg-indigo-50/50"
                  }`}
                  onClick={() => {
                    setOpen(false);
                    if (!item.read && getUserId()) {
                      markRead(getUserId() as number, item.id).catch(() => undefined);
                    }
                  }}
                >
                  <span className="text-sm font-medium text-slate-900">{item.title}</span>
                  <span className="line-clamp-2 text-xs text-slate-600">{item.message}</span>
                </div>
              ))
            )}
          </div>
        </div>
      )}
    </div>
  );
}