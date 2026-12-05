/// Single notification row with priority + read state + actions (Phase 7).

import { useNavigate } from "react-router-dom";
import type { AppNotification } from "../../types";

const TYPE_LABELS: Record<string, string> = {
  new_match: "New match",
  deadline_reminder: "Deadline",
  deadline_changed: "Deadline changed",
  eligibility_changed: "Eligibility changed",
  benefit_changed: "Benefit updated",
  opportunity_updated: "Updated",
  opportunity_expired: "Expired",
  source_verification: "Verification",
};

const PRIORITY_DOT: Record<string, string> = {
  low: "bg-slate-400",
  normal: "bg-sky-500",
  high: "bg-orange-500",
  critical: "bg-red-600",
};

export default function NotificationItem({
  notification,
  onMarkRead,
  onMarkUnread,
}: {
  notification: AppNotification;
  onMarkRead: (id: number) => void;
  onMarkUnread: (id: number) => void;
}) {
  const navigate = useNavigate();

  function open() {
    if (notification.opportunity_id != null) {
      navigate(`/opportunities/${notification.opportunity_id}`);
    }
  }

  return (
    <div
      className={`flex flex-col gap-2 rounded-xl border p-4 shadow-sm ${
        notification.read ? "border-slate-200 bg-white" : "border-indigo-200 bg-indigo-50/60"
      }`}
    >
      <div className="flex items-start justify-between gap-2">
        <div className="flex items-center gap-2">
          <span
            className={`h-2.5 w-2.5 rounded-full ${PRIORITY_DOT[notification.priority] ?? "bg-slate-400"}`}
            aria-hidden="true"
          />
          <span
            className={`rounded-full px-2 py-0.5 text-xs font-medium ${
              notification.read ? "bg-slate-100 text-slate-600" : "bg-indigo-100 text-indigo-700"
            }`}
          >
            {TYPE_LABELS[notification.type] ?? notification.type.replace("_", " ")}
          </span>
        </div>
        {!notification.read && (
          <span className="rounded-full bg-indigo-600 px-2 py-0.5 text-[10px] font-bold uppercase text-white">
            New
          </span>
        )}
      </div>
      <button
        type="button"
        onClick={open}
        disabled={notification.opportunity_id == null}
        className="text-left"
      >
        <span className="block text-sm font-semibold text-slate-900">{notification.title}</span>
        <span className="mt-1 block text-sm text-slate-600">{notification.message}</span>
      </button>
      <div className="flex items-center justify-between gap-2">
        <span className="text-xs text-slate-400">
          {new Date(notification.created_at).toLocaleString()}
        </span>
        <div className="flex items-center gap-2">
          {notification.read ? (
            <button
              type="button"
              onClick={() => onMarkUnread(notification.id)}
              className="text-xs font-medium text-slate-500 hover:text-slate-700"
            >
              Mark unread
            </button>
          ) : (
            <button
              type="button"
              onClick={() => onMarkRead(notification.id)}
              className="text-xs font-medium text-indigo-600 hover:text-indigo-800"
            >
              Mark read
            </button>
          )}
        </div>
      </div>
    </div>
  );
}