import { useEffect, useState } from "react";
import {
  approveChange,
  getChanges,
  rejectChange,
} from "../../services/adminApi";
import { useAdminError } from "./AdminLayout";
import type { Change } from "../../types/admin";

export default function ChangesPage() {
  const [changes, setChanges] = useState<Change[]>([]);
  const [filter, setFilter] = useState("review_required");
  const [busyId, setBusyId] = useState<number | null>(null);
  const { error, setError, report } = useAdminError();

  const load = () => {
    getChanges(filter || undefined)
      .then((data) => setChanges(data.changes))
      .catch((err) => report(err, "Could not load changes."));
  };

  useEffect(load, [filter]);

  const act = (id: number, fn: (id: number) => Promise<unknown>) => {
    setBusyId(id);
    setError(null);
    fn(id)
      .then(() => load())
      .catch((err) => report(err, "Action failed."))
      .finally(() => setBusyId(null));
  };

  return (
    <div>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Detected Changes</h1>
          <p className="mt-1 text-sm text-slate-600">
            Field-level differences between a new document and the published
            opportunity. Approving a change updates the record and makes the
            new document the active retrieval source.
          </p>
        </div>
        <select
          value={filter}
          onChange={(e) => setFilter(e.target.value)}
          className="rounded-md border border-slate-300 px-3 py-1.5 text-sm focus:outline-none"
        >
          <option value="review_required">Pending review</option>
          <option value="">All</option>
          <option value="approved">Approved</option>
          <option value="rejected">Rejected</option>
        </select>
      </div>

      {error && (
        <div className="mt-4 rounded-md bg-red-50 px-4 py-2 text-sm text-red-700">
          {error}
        </div>
      )}

      <div className="mt-6 space-y-3">
        {changes.map((change) => (
          <div
            key={change.id}
            className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm"
          >
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <div className="flex flex-wrap items-center gap-2 text-xs text-slate-500">
                  <span className="rounded-full bg-slate-100 px-2 py-0.5">
                    opportunity #{change.opportunity_id}
                  </span>
                  <span className="rounded-full bg-indigo-50 px-2 py-0.5 text-indigo-700">
                    {change.field_name ?? change.change_type}
                  </span>
                  {change.confidence != null && (
                    <span>{Math.round(change.confidence * 100)}% confidence</span>
                  )}
                </div>
                <div className="mt-2 grid gap-1 text-sm sm:grid-cols-2">
                  <div className="rounded-md bg-slate-50 px-3 py-2">
                    <div className="text-xs text-slate-400">Before</div>
                    <div className="text-slate-700">
                      {change.old_value || "—"}
                    </div>
                  </div>
                  <div className="rounded-md bg-green-50 px-3 py-2">
                    <div className="text-xs text-green-500">After</div>
                    <div className="text-green-800">{change.new_value || "—"}</div>
                  </div>
                </div>
              </div>
              {change.status === "review_required" ? (
                <div className="flex gap-2">
                  <button
                    onClick={() => act(change.id, approveChange)}
                    disabled={busyId === change.id}
                    className="rounded bg-green-600 px-3 py-1 text-xs font-semibold text-white hover:bg-green-700 disabled:opacity-50"
                  >
                    Approve
                  </button>
                  <button
                    onClick={() => act(change.id, rejectChange)}
                    disabled={busyId === change.id}
                    className="rounded border border-red-200 px-3 py-1 text-xs font-medium text-red-600 hover:bg-red-50 disabled:opacity-50"
                  >
                    Reject
                  </button>
                </div>
              ) : (
                <span
                  className={`rounded-full px-2 py-1 text-xs font-medium ${
                    change.status === "approved"
                      ? "bg-green-100 text-green-700"
                      : "bg-slate-100 text-slate-500"
                  }`}
                >
                  {change.status}
                </span>
              )}
            </div>
          </div>
        ))}
        {changes.length === 0 && (
          <div className="rounded-xl border border-slate-200 bg-white px-4 py-10 text-center text-sm text-slate-400">
            No changes to show.
          </div>
        )}
      </div>
    </div>
  );
}