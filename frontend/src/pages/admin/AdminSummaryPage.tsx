import { useEffect, useState } from "react";
import { getSummary } from "../../services/adminApi";
import { useAdminError } from "./AdminLayout";
import type { AdminSummary } from "../../types/admin";

export default function AdminSummaryPage() {
  const [summary, setSummary] = useState<AdminSummary | null>(null);
  const { error, report } = useAdminError();

  useEffect(() => {
    getSummary()
      .then(setSummary)
      .catch((err) => report(err, "Could not load summary."));
  }, []);

  if (error) {
    return (
      <div className="rounded-md bg-red-50 px-4 py-2 text-sm text-red-700">
        {error}
      </div>
    );
  }

  const cards = summary
    ? [
        {
          label: "Published opportunities",
          value: summary.opportunities.published,
          sub: `${summary.opportunities.expired} expired`,
        },
        {
          label: "Discoveries awaiting review",
          value:
            summary.discoveries.pending +
            summary.discoveries.review_required +
            summary.discoveries.duplicate_review,
          sub: "pending + review required + duplicates",
        },
        {
          label: "Changes pending review",
          value: summary.changes.pending_review,
          sub: "field-level updates",
        },
        {
          label: "Monitored sources",
          value: summary.sources.monitored,
          sub: `${summary.sources.failing} failing of ${summary.sources.total}`,
        },
      ]
    : [];

  return (
    <div>
      <h1 className="text-xl font-bold text-slate-900">Console Overview</h1>
      <p className="mt-1 text-sm text-slate-600">
        The monitoring pipeline discovers documents from trusted sources,
        validates them, and queues them for review. Only published and verified
        opportunities are shown to students.
      </p>

      <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {cards.map((card) => (
          <div
            key={card.label}
            className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm"
          >
            <div className="text-3xl font-bold text-slate-900">{card.value}</div>
            <div className="mt-1 text-sm font-medium text-slate-600">
              {card.label}
            </div>
            <div className="text-xs text-slate-400">{card.sub}</div>
          </div>
        ))}
      </div>

      <div className="mt-6 rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <h2 className="font-semibold text-slate-900">Lifecycle</h2>
        <p className="mt-1 text-sm text-slate-600">
          Discovered documents flow from validation to publishing; changes to an
          existing opportunity are captured as reviewable field updates; expired
          deadlines are moved to the expired state automatically.
        </p>
        <pre className="mt-3 overflow-auto rounded-md bg-slate-50 p-3 text-xs text-slate-600">
{`discovered -> extraction_pending -> extracted -> validation_pending -> published
                                 \`-> review_required -> (approve) -> published
                                 \`-> validation_failed / extraction_failed -> reprocess
duplicate_review_required -> (approve) -> apply changes + new document version
                         \`-> (reject) -> keep current published record
published -> (deadline passed) -> expired`}
        </pre>
      </div>
    </div>
  );
}