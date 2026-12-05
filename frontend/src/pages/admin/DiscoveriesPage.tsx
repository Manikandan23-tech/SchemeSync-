import { useEffect, useState } from "react";
import {
  approveDiscovery,
  getDiscoveries,
  rejectDiscovery,
  reprocessDiscovery,
} from "../../services/adminApi";
import { useAdminError } from "./AdminLayout";
import type { Discovery } from "../../types/admin";

const STATUS_LABELS: Record<string, string> = {
  discovered: "Discovered",
  extraction_pending: "Extraction pending",
  extracted: "Extracted",
  validation_pending: "Validation pending",
  review_required: "Review required",
  validation_failed: "Validation failed",
  extraction_failed: "Extraction failed",
  duplicate_review_required: "Duplicate / change",
  published: "Published",
  rejected: "Rejected",
};

const COLORS: Record<string, string> = {
  discovered: "bg-slate-100 text-slate-700",
  validation_pending: "bg-blue-100 text-blue-700",
  review_required: "bg-amber-100 text-amber-700",
  validation_failed: "bg-red-100 text-red-700",
  extraction_failed: "bg-red-100 text-red-700",
  duplicate_review_required: "bg-purple-100 text-purple-700",
  published: "bg-green-100 text-green-700",
  rejected: "bg-slate-200 text-slate-500",
};

export default function DiscoveriesPage() {
  const [discoveries, setDiscoveries] = useState<Discovery[]>([]);
  const [filter, setFilter] = useState<string>("");
  const [busyId, setBusyId] = useState<number | null>(null);
  const [expanded, setExpanded] = useState<number | null>(null);
  const { error, setError, report } = useAdminError();

  const load = () => {
    getDiscoveries(filter || undefined)
      .then((data) => setDiscoveries(data.discoveries))
      .catch((err) => report(err, "Could not load discoveries."));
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

  const selected = discoveries.find((d) => d.id === expanded);

  return (
    <div>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Discoveries</h1>
          <p className="mt-1 text-sm text-slate-600">
            Review documents found by the monitoring pipeline. Approve to
            publish (creating or updating the opportunity and its knowledge
            document) or reject to discard.
          </p>
        </div>
        <select
          value={filter}
          onChange={(e) => setFilter(e.target.value)}
          className="rounded-md border border-slate-300 px-3 py-1.5 text-sm focus:outline-none"
        >
          <option value="">All statuses</option>
          {Object.entries(STATUS_LABELS).map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </select>
      </div>

      {error && (
        <div className="mt-4 rounded-md bg-red-50 px-4 py-2 text-sm text-red-700">
          {error}
        </div>
      )}

      <div className="mt-6 space-y-3">
        {discoveries.map((discovery) => (
          <div
            key={discovery.id}
            className="rounded-xl border border-slate-200 bg-white shadow-sm"
          >
            <div className="flex flex-wrap items-center justify-between gap-3 px-4 py-3">
              <div className="min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  <span
                    className={`inline-block rounded-full px-2 py-0.5 text-xs font-medium ${
                      COLORS[discovery.status] ?? "bg-slate-100 text-slate-700"
                    }`}
                  >
                    {STATUS_LABELS[discovery.status] ?? discovery.status}
                  </span>
                  {discovery.duplicate_of && (
                    <span className="rounded-full bg-purple-50 px-2 py-0.5 text-xs text-purple-700">
                      duplicates opportunity #{discovery.duplicate_of}
                    </span>
                  )}
                  <span className="rounded-full bg-slate-100 px-2 py-0.5 text-xs text-slate-600">
                    v{discovery.version}
                  </span>
                </div>
                <div className="mt-1 truncate font-semibold text-slate-900">
                  {discovery.title}
                </div>
                <div className="truncate text-xs text-slate-500">
                  {discovery.source_url}
                </div>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <button
                  onClick={() => setExpanded(expanded === discovery.id ? null : discovery.id)}
                  className="rounded border border-slate-200 px-2 py-1 text-xs font-medium text-slate-600 hover:bg-slate-50"
                >
                  {expanded === discovery.id ? "Hide" : "Details"}
                </button>
                {discovery.status !== "published" && (
                  <button
                    onClick={() => act(discovery.id, approveDiscovery)}
                    disabled={busyId === discovery.id}
                    className="rounded bg-green-600 px-3 py-1 text-xs font-semibold text-white hover:bg-green-700 disabled:opacity-50"
                  >
                    Approve
                  </button>
                )}
                {discovery.status !== "published" && discovery.status !== "rejected" && (
                  <button
                    onClick={() => act(discovery.id, rejectDiscovery)}
                    disabled={busyId === discovery.id}
                    className="rounded border border-red-200 px-3 py-1 text-xs font-medium text-red-600 hover:bg-red-50 disabled:opacity-50"
                  >
                    Reject
                  </button>
                )}
                <button
                  onClick={() => act(discovery.id, reprocessDiscovery)}
                  disabled={busyId === discovery.id}
                  className="rounded border border-slate-200 px-2 py-1 text-xs font-medium text-slate-600 hover:bg-slate-100 disabled:opacity-50"
                >
                  Reprocess
                </button>
              </div>
            </div>

            {expanded === discovery.id && selected && (
              <div className="border-t border-slate-100 px-4 py-3">
                <div className="grid gap-4 lg:grid-cols-2">
                  <div>
                    <h3 className="text-xs font-semibold uppercase text-slate-500">
                      Extracted data
                    </h3>
                    <pre className="mt-2 max-h-72 overflow-auto rounded-md bg-slate-50 p-3 text-xs text-slate-700">
                      {JSON.stringify(discovery.extracted_data, null, 2)}
                    </pre>
                  </div>
                  <div>
                    <h3 className="text-xs font-semibold uppercase text-slate-500">
                      Validation errors
                    </h3>
                    <pre className="mt-2 max-h-72 overflow-auto rounded-md bg-slate-50 p-3 text-xs text-slate-700">
                      {JSON.stringify(discovery.validation_errors, null, 2)}
                    </pre>
                  </div>
                </div>
              </div>
            )}
          </div>
        ))}
        {discoveries.length === 0 && (
          <div className="rounded-xl border border-slate-200 bg-white px-4 py-10 text-center text-sm text-slate-400">
            No discoveries{filter ? ` with status "${filter}"` : ""}. Run a
            source check to start discovering documents.
          </div>
        )}
      </div>
    </div>
  );
}