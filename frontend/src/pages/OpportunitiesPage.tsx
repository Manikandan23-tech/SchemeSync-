import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import Header from "../components/Header";
import { getOpportunities } from "../services/api";
import SaveTrackButtons from "../components/notifications/SaveTrackButtons";
import type { Opportunity } from "../types";

const FILTERS = [
  { label: "All", value: undefined },
  { label: "Scholarships", value: "scholarship" },
  { label: "Loans", value: "education_loan" },
  { label: "Government Schemes", value: "government_scheme" },
];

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

export default function OpportunitiesPage() {
  const [activeFilter, setActiveFilter] = useState<string | undefined>(undefined);
  const [opportunities, setOpportunities] = useState<Opportunity[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let mounted = true;
    setLoading(true);
    setError(null);
    getOpportunities({ type: activeFilter, page: 1, page_size: 100 })
      .then((data) => {
        if (mounted) setOpportunities(data.items);
      })
      .catch(() => {
        if (mounted) setError("Unable to load opportunities. Please try again later.");
      })
      .finally(() => {
        if (mounted) setLoading(false);
      });
    return () => {
      mounted = false;
    };
  }, [activeFilter]);

  return (
    <div className="min-h-screen bg-slate-50">
      <Header />
      <main className="mx-auto max-w-6xl px-4 py-10">
        <h1 className="text-2xl font-bold text-slate-900">Opportunities</h1>
        <p className="mt-1 text-sm text-slate-600">
          Browse scholarships, education loans and government schemes.
        </p>

        <div className="mt-6 flex flex-wrap gap-2">
          {FILTERS.map((filter) => (
            <button
              key={filter.label}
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
        </div>

        <div className="mt-6">
          {loading && (
            <p className="text-slate-500">Loading opportunities...</p>
          )}
          {error && !loading && (
            <p className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
              {error}
            </p>
          )}
          {!loading && !error && opportunities.length === 0 && (
            <p className="text-slate-500">
              No opportunities found. Please try another filter.
            </p>
          )}
          {!loading && !error && opportunities.length > 0 && (
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {opportunities.map((opportunity) => (
                <div
                  key={opportunity.id}
                  className="flex flex-col rounded-xl border border-slate-200 bg-white p-5 shadow-sm"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="rounded-full bg-indigo-50 px-2.5 py-1 text-xs font-medium text-indigo-700">
                      {opportunity.type.replace("_", " ")}
                    </span>
                    {opportunity.state && (
                      <span className="text-xs text-slate-500">
                        {opportunity.state}
                      </span>
                    )}
                  </div>
                  <h2 className="mt-3 text-base font-semibold text-slate-900">
                    {opportunity.name}
                  </h2>
                  <p className="mt-1 text-sm text-slate-600">
                    {opportunity.provider}
                  </p>
                  <p className="mt-2 text-sm text-slate-500">
                    Deadline: {formatDate(opportunity.deadline)}
                  </p>
                  <div className="mt-4 flex-1" />
                  <div className="mt-4 flex items-center justify-between gap-2">
                    <SaveTrackButtons opportunityId={opportunity.id} compact />
                    <Link
                      to={`/opportunities/${opportunity.id}`}
                      className="inline-flex rounded-lg bg-indigo-600 px-4 py-1.5 text-sm font-medium text-white transition-colors hover:bg-indigo-700"
                    >
                      View Details
                    </Link>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </main>
    </div>
  );
}