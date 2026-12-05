/// A single tracked opportunity row with status + tracking controls (Phase 7).

import { useState } from "react";
import { Link } from "react-router-dom";
import type { TrackingStatus, TrackedOpportunity } from "../../types";
import { setOpportunityStatus, trackOpportunity } from "../../services/personalizationApi";
import DeadlineCard from "./DeadlineCard";

const STATUS_OPTIONS: TrackingStatus[] = ["saved", "interested", "applied", "rejected"];

const STATUS_STYLES: Record<TrackingStatus, string> = {
  saved: "bg-indigo-100 text-indigo-700",
  interested: "bg-sky-100 text-sky-700",
  applied: "bg-green-100 text-green-700",
  rejected: "bg-red-100 text-red-700",
  unsaved: "bg-slate-100 text-slate-500",
};

export default function TrackedOpportunityCard({
  item,
  userId,
  onChanged,
}: {
  item: TrackedOpportunity;
  userId: number;
  onChanged?: () => void;
}) {
  const [status, setStatus] = useState<TrackingStatus>(item.status);
  const [tracking, setTracking] = useState(item.tracking_enabled);
  const [busy, setBusy] = useState(false);
  const [alert, setAlert] = useState<string | null>(null);

  async function updateStatus(next: string) {
    setBusy(true);
    setAlert(null);
    try {
      const result = await setOpportunityStatus(userId, item.opportunity_id, next);
      setStatus(result.status);
      onChanged?.();
    } catch {
      setAlert("Could not update status.");
    } finally {
      setBusy(false);
    }
  }

  async function toggleTracking() {
    setBusy(true);
    setAlert(null);
    try {
      const result = await trackOpportunity(userId, item.opportunity_id, !tracking);
      setTracking(result.tracking_enabled);
      onChanged?.();
    } catch {
      setAlert("Could not update tracking.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="flex flex-col gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0">
          <Link
            to={`/opportunities/${item.opportunity_id}`}
            className="text-sm font-semibold text-slate-900 hover:text-indigo-700 hover:underline"
          >
            {item.name}
          </Link>
          <p className="text-xs text-slate-500">{item.provider}</p>
        </div>
        <span
          className={`rounded-full px-2.5 py-1 text-xs font-semibold ${STATUS_STYLES[status] ?? STATUS_STYLES.saved}`}
        >
          {status}
        </span>
      </div>

      {item.deadline && (
        <div className="flex items-center gap-2">
          <DeadlineCard
            bucket={item.deadline_bucket}
            label={item.deadline_label}
            deadline={item.deadline}
          />
          {item.days_remaining !== null && (
            <span className="text-xs text-slate-500">
              {item.days_remaining === 0
                ? "due today"
                : `${item.days_remaining} day(s) left`}
            </span>
          )}
        </div>
      )}

      <div className="mt-auto flex flex-wrap items-center justify-between gap-2">
        <select
          value={status}
          onChange={(event) => updateStatus(event.target.value)}
          disabled={busy}
          aria-label="Update application status"
          className="rounded-md border border-slate-300 bg-white px-2 py-1 text-xs text-slate-700 focus:border-indigo-500 focus:outline-none"
        >
          {STATUS_OPTIONS.map((option) => (
            <option key={option} value={option}>
              {option}
            </option>
          ))}
        </select>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={toggleTracking}
            disabled={busy}
            aria-label={tracking ? "Stop tracking this opportunity" : "Track deadlines and changes"}
            className={`rounded-md border px-2.5 py-1 text-xs font-medium transition-colors disabled:opacity-60 ${
              tracking
                ? "border-amber-300 bg-amber-50 text-amber-700 hover:bg-amber-100"
                : "border-slate-300 bg-white text-slate-600 hover:bg-slate-50"
            }`}
          >
            {tracking ? "Alerts on" : "Alerts off"}
          </button>
          <Link
            to={`/opportunities/${item.opportunity_id}`}
            className="rounded-md bg-indigo-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-indigo-700"
          >
            View
          </Link>
        </div>
      </div>
      {alert && <p className="text-xs text-red-600">{alert}</p>}
    </div>
  );
}