import { Link } from "react-router-dom";
import type { RecommendationItem } from "../../types";

const TYPE_LABELS: Record<string, string> = {
  scholarship: "Scholarship",
  education_loan: "Education Loan",
  government_scheme: "Government Scheme",
  fellowship: "Fellowship",
  grant: "Grant",
};

function formatDate(value: string | null): string {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleDateString("en-IN", {
    day: "numeric",
    month: "short",
    year: "numeric",
  });
}

export default function RecommendationCard({ item }: { item: RecommendationItem }) {
  const eligible = item.eligibility_status === "eligible";
  const potentially = item.eligibility_status === "potentially_eligible";

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="font-semibold text-slate-900">{item.name}</p>
          <p className="mt-0.5 truncate text-sm text-slate-600">{item.provider}</p>
          <span className="mt-2 inline-block rounded-full bg-indigo-50 px-2.5 py-0.5 text-xs font-medium text-indigo-700">
            {TYPE_LABELS[item.type] ?? item.type}
          </span>
        </div>
        <div className="flex flex-col items-end gap-0.5">
          <span className="text-base font-bold text-indigo-700">
            {item.match_score}% Match
          </span>
          <span className="text-[11px] capitalize text-slate-500">
            {item.match_level.split("_").join(" ")}
          </span>
        </div>
      </div>

      <div className="mt-3">
        {eligible && (
          <span className="inline-flex items-center gap-1 rounded-full bg-green-50 px-2.5 py-0.5 text-xs font-medium text-green-700">
            <span className="h-2 w-2 rounded-full bg-green-500" /> Eligible
          </span>
        )}
        {potentially && (
          <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 px-2.5 py-0.5 text-xs font-medium text-amber-700">
            <span className="h-2 w-2 rounded-full bg-amber-500" /> Potentially Eligible
          </span>
        )}
      </div>

      {item.matched_criteria.length > 0 && (
        <ul className="mt-3 space-y-1">
          {item.matched_criteria.map((criterion) => (
            <li key={criterion} className="flex items-center gap-2 text-xs text-slate-700">
              <span className="text-green-600">✓</span> {criterion}
            </li>
          ))}
        </ul>
      )}

      {item.missing_information.length > 0 && (
        <ul className="mt-2 space-y-1">
          {item.missing_information.map((info) => (
            <li key={info} className="flex items-center gap-2 text-xs text-amber-700">
              <span>⚠</span> {info} required to confirm
            </li>
          ))}
        </ul>
      )}

      {item.benefit && (
        <p className="mt-2 text-xs text-slate-600">{item.benefit}</p>
      )}

      <p className="mt-2 text-xs text-slate-500">Deadline: {formatDate(item.deadline)}</p>

      <div className="mt-3 flex flex-wrap gap-2">
        <Link
          to={`/opportunities/${item.opportunity_id}`}
          className="rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-medium text-white transition-colors hover:bg-indigo-700"
        >
          View Details
        </Link>
        {item.application_url && (
          <a
            href={item.application_url}
            target="_blank"
            rel="noopener noreferrer"
            className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 transition-colors hover:bg-slate-100"
          >
            Official Source
          </a>
        )}
      </div>
    </div>
  );
}