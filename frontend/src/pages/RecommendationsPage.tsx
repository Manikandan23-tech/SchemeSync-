import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import Header from "../components/Header";
import { loadRecommendations } from "../lib/recommendationStore";
import type { RecommendationItem } from "../types";

const TYPE_FILTERS = [
  { label: "All", value: "all" },
  { label: "Scholarships", value: "scholarship" },
  { label: "Education Loans", value: "education_loan" },
  { label: "Government Schemes", value: "government_scheme" },
  { label: "Fellowships", value: "fellowship" },
  { label: "Grants", value: "grant" },
];

const TYPE_LABELS: Record<string, string> = {
  scholarship: "Scholarship",
  education_loan: "Education Loan",
  government_scheme: "Government Scheme",
  fellowship: "Fellowship",
  grant: "Grant",
};

const DISCLAIMER =
  "Recommendations are based on the profile information provided and the " +
  "eligibility criteria available in our database. They are not an official " +
  "approval or guarantee of eligibility. Please verify the latest criteria, " +
  "deadline, and application process on the official source before applying.";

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

function RecommendationCard({ item }: { item: RecommendationItem }) {
  const eligible = item.eligibility_status === "eligible";
  const potentially = item.eligibility_status === "potentially_eligible";

  return (
    <div className="flex flex-col rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
      <div className="flex items-start justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold text-slate-900">{item.name}</h2>
          <p className="mt-0.5 text-sm text-slate-600">{item.provider}</p>
          <span className="mt-2 inline-block rounded-full bg-indigo-50 px-2.5 py-1 text-xs font-medium text-indigo-700">
            {TYPE_LABELS[item.type] ?? item.type}
          </span>
        </div>
        <div className="flex flex-col items-end gap-1">
          <span className="text-lg font-bold text-indigo-700">
            {item.match_score}% Match
          </span>
          <span className="text-xs capitalize text-slate-500">
            {item.match_level.replace("_", " ")}
          </span>
        </div>
      </div>

      <div className="mt-3">
        {eligible && (
          <span className="inline-flex items-center gap-1 rounded-full bg-green-50 px-2.5 py-1 text-xs font-medium text-green-700">
            <span className="h-2 w-2 rounded-full bg-green-500" /> Eligible
          </span>
        )}
        {potentially && (
          <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 px-2.5 py-1 text-xs font-medium text-amber-700">
            <span className="h-2 w-2 rounded-full bg-amber-500" /> Potentially Eligible
          </span>
        )}
      </div>

      {item.matched_criteria.length > 0 && (
        <div className="mt-3">
          <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
            Why this matches
          </h3>
          <ul className="mt-1 space-y-1">
            {item.matched_criteria.map((criterion) => (
              <li key={criterion} className="flex items-center gap-2 text-sm text-slate-700">
                <span className="text-green-600">✓</span> {criterion}
              </li>
            ))}
          </ul>
        </div>
      )}

      {item.missing_information.length > 0 && (
        <div className="mt-3">
          <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
            Missing information
          </h3>
          <ul className="mt-1 space-y-1">
            {item.missing_information.map((info) => (
              <li key={info} className="flex items-center gap-2 text-sm text-amber-700">
                <span>⚠</span> {info} is required to confirm eligibility
              </li>
            ))}
          </ul>
        </div>
      )}

      {item.benefit && (
        <p className="mt-3 text-sm text-slate-600">
          <span className="font-medium text-slate-900">Benefit:</span> {item.benefit}
        </p>
      )}

      <p className="mt-2 text-sm text-slate-500">
        Deadline: {formatDate(item.deadline)}
      </p>

      <div className="mt-4 flex-1" />
      <div className="mt-4 flex flex-wrap gap-2">
        <Link
          to={`/opportunities/${item.opportunity_id}`}
          className="inline-flex items-center rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-indigo-700"
        >
          View Details
        </Link>
        {item.application_url && (
          <a
            href={item.application_url}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700 transition-colors hover:bg-slate-100"
          >
            Official Source
          </a>
        )}
      </div>
    </div>
  );
}

export default function RecommendationsPage() {
  const stored = loadRecommendations();
  const [activeFilter, setActiveFilter] = useState("all");
  const [eligibleOnly, setEligibleOnly] = useState(false);

  const filtered = useMemo(() => {
    const items = stored?.recommendations ?? [];
    return items.filter((item) => {
      if (activeFilter !== "all" && item.type !== activeFilter) return false;
      if (eligibleOnly && item.eligibility_status !== "eligible") return false;
      return true;
    });
  }, [stored, activeFilter, eligibleOnly]);

  return (
    <div className="min-h-screen bg-slate-50">
      <Header />
      <main className="mx-auto max-w-5xl px-4 py-10">
        <h1 className="text-2xl font-bold text-slate-900">
          Recommended Opportunities
        </h1>
        <p className="mt-1 text-sm text-slate-600">
          A match score reflects how well the profile information matches the
          published criteria. It is a recommendation strength, not an approval
          probability.
        </p>

        {!stored || stored.recommendations.length === 0 ? (
          <div className="mt-8 rounded-xl border border-slate-200 bg-white p-10 text-center shadow-sm">
            <p className="text-slate-700">No matching opportunities found.</p>
            <p className="mt-1 text-sm text-slate-500">
              Try updating your profile information or checking additional
              opportunities later.
            </p>
            <Link
              to="/profile"
              className="mt-4 inline-block rounded-lg bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-indigo-700"
            >
              Update Your Profile
            </Link>
          </div>
        ) : (
          <>
            <div className="mt-6 flex flex-wrap items-center gap-2">
              {TYPE_FILTERS.map((filter) => (
                <button
                  key={filter.value}
                  onClick={() => setActiveFilter(filter.value)}
                  className={`rounded-full px-4 py-2 text-sm font-medium transition-colors ${
                    activeFilter === filter.value
                      ? "bg-indigo-600 text-white"
                      : "bg-white text-slate-700 border border-slate-300 hover:bg-slate-100"
                  }`}
                >
                  {filter.label}
                </button>
              ))}
              <label className="ml-auto flex items-center gap-2 text-sm text-slate-700">
                <input
                  type="checkbox"
                  checked={eligibleOnly}
                  onChange={(e) => setEligibleOnly(e.target.checked)}
                  className="h-4 w-4 rounded border-slate-300 text-indigo-600"
                />
                Eligible only
              </label>
            </div>

            <p className="mt-4 text-sm text-slate-500">
              {filtered.length} of {stored.recommendations.length} opportunities shown
            </p>

            {filtered.length === 0 ? (
              <div className="mt-4 rounded-xl border border-slate-200 bg-white p-8 text-center shadow-sm">
                <p className="text-slate-700">No matching opportunities found.</p>
                <p className="mt-1 text-sm text-slate-500">
                  Try changing the filters above or updating your profile.
                </p>
              </div>
            ) : (
              <div className="mt-4 grid gap-4 lg:grid-cols-2">
                {filtered.map((item) => (
                  <RecommendationCard key={item.opportunity_id} item={item} />
                ))}
              </div>
            )}
          </>
        )}

        <p className="mt-8 rounded-lg border border-slate-200 bg-slate-100/60 px-4 py-3 text-xs leading-relaxed text-slate-600">
          {DISCLAIMER}
        </p>
      </main>
    </div>
  );
}