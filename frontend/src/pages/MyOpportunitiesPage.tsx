
/// My Opportunities: saved/tracked list with search, filters and sorting.

import { useCallback, useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import Header from "../components/Header";
import TrackedOpportunityCard from "../components/notifications/TrackedOpportunityCard";
import type { TrackingStatus, TrackedOpportunity } from "../types";
import { listMyOpportunities } from "../services/personalizationApi";
import { getUserId } from "../lib/userStore";

const TYPE_LABELS: Record<string, string> = {
  scholarship: "Scholarship",
  education_loan: "Education Loan",
  government_scheme: "Government Scheme",
  fellowship: "Fellowship",
  grant: "Grant",
};

const SECTIONS: {
  key: string;
  label: string;
  status?: TrackingStatus;
}[] = [
  { key: "all", label: "All saved" },
  { key: "tracking", label: "Tracking" },
  { key: "saved", label: "Saved", status: "saved" },
  { key: "interested", label: "Interested", status: "interested" },
  { key: "applied", label: "Applied", status: "applied" },
  { key: "rejected", label: "Rejected", status: "rejected" },
];

type SortKey =
  | "deadline"
  | "recently_saved"
  | "recently_updated"
  | "type";

export default function MyOpportunitiesPage() {
  const userId = getUserId();

  const [items, setItems] = useState<TrackedOpportunity[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [section, setSection] = useState("all");
  const [typeFilter, setTypeFilter] = useState("");
  const [search, setSearch] = useState("");
  const [sort, setSort] = useState<SortKey>("deadline");

  const refresh = useCallback(async () => {
    const id = getUserId();

    if (!id) {
      setItems([]);
      return;
    }

    if (section === "tracking") {
      const data = await listMyOpportunities(id, {
        tracking_only: true,
      });
      setItems(data.items);
      return;
    }

    const status = SECTIONS.find(
      (entry) => entry.key === section
    )?.status;

    const data = await listMyOpportunities(
      id,
      status ? { status } : {}
    );

    setItems(data.items);
  }, [section]);

  useEffect(() => {
    let active = true;

    setLoading(true);
    setError(null);

    refresh()
      .catch(() => {
        if (active) {
          setError("Could not load your saved opportunities.");
        }
      })
      .finally(() => {
        if (active) {
          setLoading(false);
        }
      });

    return () => {
      active = false;
    };
  }, [refresh]);

  const filtered = useMemo(() => {
    let result = [...items];

    if (typeFilter) {
      result = result.filter(
        (item) => item.type === typeFilter
      );
    }

    const query = search.trim().toLowerCase();

    if (query) {
      result = result.filter(
        (item) =>
          item.name.toLowerCase().includes(query) ||
          item.provider.toLowerCase().includes(query)
      );
    }

    result.sort((a, b) => {
      if (sort === "deadline") {
        const left = a.deadline ?? "9999-12-31";
        const right = b.deadline ?? "9999-12-31";
        return left.localeCompare(right);
      }

      if (sort === "recently_saved") {
        return b.saved_at.localeCompare(a.saved_at);
      }

      if (sort === "recently_updated") {
        return b.updated_at.localeCompare(a.updated_at);
      }

      return a.type.localeCompare(b.type);
    });

    return result;
  }, [items, typeFilter, search, sort]);

  const availableTypes = useMemo(
    () => [...new Set(items.map((item) => item.type))].sort(),
    [items]
  );

  function resetFilters() {
    setSearch("");
    setTypeFilter("");
    setSort("deadline");
  }

  return (
    <div className="min-h-screen bg-slate-50">
      <Header />

      <main className="mx-auto max-w-6xl px-4 py-8 sm:px-6">
        {/* Page heading */}
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <p className="text-sm font-medium text-indigo-600">
              STUDENT WORKSPACE
            </p>

            <h1 className="mt-1 text-2xl font-bold text-slate-900">
              My Opportunities
            </h1>

            <p className="mt-2 max-w-xl text-sm text-slate-600">
              Manage your saved opportunities, monitor deadlines,
              and keep track of your application progress.
            </p>
          </div>

          <Link
            to="/opportunities"
            className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-slate-700 transition-colors hover:bg-slate-100"
          >
            Browse Opportunities
          </Link>
        </div>

        {/* No profile */}
        {!userId ? (
          <div className="mt-8 rounded-xl border border-indigo-200 bg-indigo-50 p-6">
            <h2 className="font-semibold text-indigo-900">
              Set up your student profile
            </h2>

            <p className="mt-2 text-sm text-indigo-800">
              Create your profile before saving and tracking
              personalized opportunities.
            </p>

            <Link
              to="/profile"
              className="mt-4 inline-flex rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700"
            >
              Complete Profile
            </Link>
          </div>
        ) : (
          <>
            {/* Result summary */}
            <div className="mt-7 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white px-5 py-4">
              <div>
                <p className="text-sm text-slate-500">
                  Opportunities in this section
                </p>

                <p className="mt-1 text-2xl font-bold text-slate-900">
                  {loading ? "—" : filtered.length}
                </p>
              </div>

              <Link
                to="/dashboard"
                className="text-sm font-medium text-indigo-600 hover:text-indigo-800"
              >
                Back to Dashboard →
              </Link>
            </div>

            {/* Sections */}
            <div className="mt-6 border-b border-slate-200">
              <div className="flex flex-wrap gap-2 pb-3">
                {SECTIONS.map((entry) => (
                  <button
                    key={entry.key}
                    type="button"
                    onClick={() => setSection(entry.key)}
                    className={`rounded-full px-4 py-2 text-sm font-medium transition-colors ${
                      section === entry.key
                        ? "bg-indigo-600 text-white"
                        : "border border-slate-200 bg-white text-slate-600 hover:bg-slate-100"
                    }`}
                  >
                    {entry.label}
                  </button>
                ))}
              </div>
            </div>

            {/* Search and filters */}
            <div className="mt-5 rounded-xl border border-slate-200 bg-white p-4">
              <div className="grid gap-4 md:grid-cols-3">
                <div className="md:col-span-1">
                  <label
                    htmlFor="opportunity-search"
                    className="mb-1.5 block text-sm font-medium text-slate-700"
                  >
                    Search opportunities
                  </label>

                  <input
                    id="opportunity-search"
                    type="text"
                    value={search}
                    onChange={(event) => setSearch(event.target.value)}
                    placeholder="Search name or provider..."
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
                  />
                </div>

                <div>
                  <label
                    htmlFor="type-filter"
                    className="mb-1.5 block text-sm font-medium text-slate-700"
                  >
                    Opportunity type
                  </label>

                  <select
                    id="type-filter"
                    value={typeFilter}
                    onChange={(event) =>
                      setTypeFilter(event.target.value)
                    }
                    className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-700 outline-none focus:border-indigo-500"
                  >
                    <option value="">All types</option>

                    {availableTypes.map((type) => (
                      <option key={type} value={type}>
                        {TYPE_LABELS[type] ?? type.replace("_", " ")}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label
                    htmlFor="sort-opportunities"
                    className="mb-1.5 block text-sm font-medium text-slate-700"
                  >
                    Sort by
                  </label>

                  <select
                    id="sort-opportunities"
                    value={sort}
                    onChange={(event) =>
                      setSort(event.target.value as SortKey)
                    }
                    className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-700 outline-none focus:border-indigo-500"
                  >
                    <option value="deadline">
                      Deadline soonest
                    </option>
                    <option value="recently_saved">
                      Recently saved
                    </option>
                    <option value="recently_updated">
                      Recently updated
                    </option>
                    <option value="type">
                      Opportunity type
                    </option>
                  </select>
                </div>
              </div>

              {(search || typeFilter) && (
                <div className="mt-3 flex justify-end">
                  <button
                    type="button"
                    onClick={resetFilters}
                    className="text-sm font-medium text-indigo-600 hover:text-indigo-800"
                  >
                    Clear search and filters
                  </button>
                </div>
              )}
            </div>

            {/* Opportunity list */}
            <div className="mt-6">
              {loading ? (
                <div className="rounded-xl border border-slate-200 bg-white px-4 py-12 text-center">
                  <p className="text-sm text-slate-500">
                    Loading your opportunities...
                  </p>
                </div>
              ) : error ? (
                <div className="rounded-xl border border-red-200 bg-red-50 px-5 py-8 text-center">
                  <p className="text-sm font-medium text-red-700">
                    {error}
                  </p>

                  <button
                    type="button"
                    onClick={() => {
                      setLoading(true);
                      setError(null);
                      refresh()
                        .catch(() =>
                          setError(
                            "Could not load your saved opportunities."
                          )
                        )
                        .finally(() => setLoading(false));
                    }}
                    className="mt-4 rounded-lg bg-red-600 px-4 py-2 text-sm font-semibold text-white hover:bg-red-700"
                  >
                    Try Again
                  </button>
                </div>
              ) : filtered.length === 0 ? (
                <div className="rounded-xl border border-dashed border-slate-300 bg-white px-5 py-14 text-center">
                  <h2 className="text-lg font-semibold text-slate-800">
                    {items.length === 0
                      ? "No opportunities here yet"
                      : "No matching opportunities"}
                  </h2>

                  <p className="mx-auto mt-2 max-w-md text-sm text-slate-500">
                    {items.length === 0
                      ? "Browse available scholarships, education loans, and schemes. Save the opportunities that interest you to manage them here."
                      : "Try changing your search or filters to find the opportunities you're looking for."}
                  </p>

                  {items.length === 0 ? (
                    <Link
                      to="/opportunities"
                      className="mt-5 inline-flex rounded-lg bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-indigo-700"
                    >
                      Explore Opportunities
                    </Link>
                  ) : (
                    <button
                      type="button"
                      onClick={resetFilters}
                      className="mt-5 rounded-lg bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-indigo-700"
                    >
                      Clear Filters
                    </button>
                  )}
                </div>
              ) : (
                <>
                  <p className="mb-3 text-sm text-slate-500">
                    Showing {filtered.length}{" "}
                    {filtered.length === 1
                      ? "opportunity"
                      : "opportunities"}
                  </p>

                  <div className="grid gap-4 md:grid-cols-2">
                    {filtered.map((item) => (
                      <TrackedOpportunityCard
                        key={item.opportunity_id}
                        item={item}
                        userId={userId as number}
                        onChanged={() => {
                          refresh().catch(() =>
                            setError(
                              "Could not refresh your opportunities."
                            )
                          );
                        }}
                      />
                    ))}
                  </div>
                </>
              )}
            </div>
          </>
        )}
      </main>
    </div>
  );
}
