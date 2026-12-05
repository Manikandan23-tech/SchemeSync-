
import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import Header from "../components/Header";
import { getOpportunity } from "../services/api";
import SaveTrackButtons from "../components/notifications/SaveTrackButtons";
import { loadRecommendations } from "../lib/recommendationStore";
import type { Opportunity } from "../types";

function formatDate(value: string | null): string {
  if (!value) return "Not specified";

  const date = new Date(value);

  if (Number.isNaN(date.getTime())) return value;

  return date.toLocaleDateString("en-IN", {
    day: "numeric",
    month: "short",
    year: "numeric",
  });
}

function formatLabel(value: string): string {
  return value
    .replace(/_/g, " ")
    .replace(/\b\w/g, (letter) => letter.toUpperCase());
}

function DetailRow({
  label,
  value,
}: {
  label: string;
  value: string | null | undefined;
}) {
  if (!value || value === "—") return null;

  return (
    <div className="grid grid-cols-1 gap-1 py-3 sm:grid-cols-3 sm:gap-4">
      <dt className="text-sm font-medium text-slate-500">
        {label}
      </dt>
      <dd className="text-sm leading-6 text-slate-900 sm:col-span-2">
        {value}
      </dd>
    </div>
  );
}

function Section({
  title,
  description,
  children,
}: {
  title: string;
  description?: string;
  children: React.ReactNode;
}) {
  return (
    <section className="border-t border-slate-100 pt-6">
      <h2 className="text-lg font-bold text-slate-900">
        {title}
      </h2>

      {description && (
        <p className="mt-1 text-sm text-slate-500">
          {description}
        </p>
      )}

      <div className="mt-4">
        {children}
      </div>
    </section>
  );
}

export default function OpportunityPage() {
  const { id } = useParams<{ id: string }>();
  const [opportunity, setOpportunity] = useState<Opportunity | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const opportunityId = Number(id);

  const stored = loadRecommendations();

  const savedMatch = stored?.recommendations.find(
    (item) => item.opportunity_id === opportunityId
  );

  useEffect(() => {
    if (!id || !Number.isInteger(Number(id)) || Number(id) <= 0) {
      setError("Invalid opportunity ID.");
      setLoading(false);
      return;
    }

    let mounted = true;

    setLoading(true);
    setError(null);
    setOpportunity(null);

    getOpportunity(id)
      .then((data) => {
        if (mounted) {
          setOpportunity(data);
        }
      })
      .catch(() => {
        if (mounted) {
          setError("Unable to load this opportunity. Please try again.");
        }
      })
      .finally(() => {
        if (mounted) {
          setLoading(false);
        }
      });

    return () => {
      mounted = false;
    };
  }, [id]);

  return (
    <div className="min-h-screen bg-slate-50">
      <Header />

      <main className="mx-auto max-w-5xl px-4 py-8 sm:px-6 lg:px-8">

        {/* Back Navigation */}
        <Link
          to="/opportunities"
          className="inline-flex items-center text-sm font-medium text-indigo-600 hover:text-indigo-800"
        >
          ← Back to Opportunities
        </Link>

        {/* Loading */}
        {loading && (
          <div className="mt-8 rounded-xl border border-slate-200 bg-white p-10 text-center">
            <p className="text-sm font-medium text-slate-600">
              Loading opportunity details...
            </p>
          </div>
        )}

        {/* Error */}
        {error && !loading && (
          <div className="mt-8 rounded-xl border border-red-200 bg-red-50 p-6">
            <h2 className="font-semibold text-red-800">
              Unable to load opportunity
            </h2>
            <p className="mt-2 text-sm text-red-700">
              {error}
            </p>
            <Link
              to="/opportunities"
              className="mt-4 inline-block text-sm font-semibold text-red-800 hover:underline"
            >
              Browse other opportunities
            </Link>
          </div>
        )}

        {/* Opportunity Details */}
        {!loading && !error && opportunity && (
          <div className="mt-6 space-y-5">

            {/* Overview */}
            <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
              <div className="flex flex-wrap items-center gap-2">
                <span className="rounded-full bg-indigo-50 px-3 py-1 text-xs font-semibold text-indigo-700">
                  {formatLabel(opportunity.type)}
                </span>

                {savedMatch && (
                  <span className="rounded-full bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-700">
                    {Math.round(savedMatch.match_score)}% Match
                  </span>
                )}
              </div>

              <h1 className="mt-4 text-2xl font-bold leading-tight text-slate-900 sm:text-3xl">
                {opportunity.name}
              </h1>

              <p className="mt-2 text-base text-slate-600">
                Provided by {opportunity.provider}
              </p>

              <div className="mt-6 border-t border-slate-100 pt-5">
                <SaveTrackButtons opportunityId={opportunity.id} />
              </div>
            </section>

            {/* About */}
            <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
              <Section
                title="About this opportunity"
                description="Understand the purpose and available assistance."
              >
                <p className="whitespace-pre-line text-sm leading-7 text-slate-700">
                  {opportunity.description || "Description is not currently available."}
                </p>
              </Section>

              {/* Benefits */}
              {opportunity.benefit && (
                <Section
                  title="Benefits and Financial Assistance"
                  description="Available benefits as recorded in the opportunity database."
                >
                  <div className="rounded-lg border border-emerald-100 bg-emerald-50 p-4">
                    <p className="whitespace-pre-line text-sm leading-7 text-emerald-900">
                      {opportunity.benefit}
                    </p>
                  </div>
                </Section>
              )}
            </section>

            {/* Eligibility */}
            <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
              <Section
                title="Eligibility Criteria"
                description="Review the eligibility information available for this opportunity."
              >
                <dl className="divide-y divide-slate-100">
                  <DetailRow
                    label="Eligible State"
                    value={opportunity.state}
                  />

                  <DetailRow
                    label="Education Level"
                    value={opportunity.education_level}
                  />

                  <DetailRow
                    label="Course / Field"
                    value={opportunity.course}
                  />

                  <DetailRow
                    label="Institution Type"
                    value={opportunity.institution_type}
                  />

                  <DetailRow
                    label="Category"
                    value={opportunity.category}
                  />

                  <DetailRow
                    label="Gender"
                    value={opportunity.gender}
                  />
                </dl>

                {!opportunity.state &&
                  !opportunity.education_level &&
                  !opportunity.course &&
                  !opportunity.institution_type &&
                  !opportunity.category &&
                  !opportunity.gender && (
                    <p className="text-sm text-slate-500">
                      Detailed eligibility information is not currently available.
                      Please verify the requirements with the official provider.
                    </p>
                  )}
              </Section>
            </section>

            {/* Required Documents */}
            <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
              <Section
                title="Required Documents"
                description="Documents listed in the available opportunity information."
              >
                {opportunity.documents && opportunity.documents.length > 0 ? (
                  <ul className="space-y-3">
                    {opportunity.documents.map((document, index) => (
                      <li
                        key={`${document}-${index}`}
                        className="flex items-start gap-3 text-sm text-slate-700"
                      >
                        <span className="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-indigo-50 text-xs font-semibold text-indigo-700">
                          {index + 1}
                        </span>
                        <span className="leading-6">{document}</span>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="text-sm text-slate-500">
                    A document checklist is not currently available.
                    Check the official application portal for the latest requirements.
                  </p>
                )}
              </Section>
            </section>

            {/* Application Information */}
            <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
              <Section
                title="Application Information"
                description="Important dates and source verification details."
              >
                <dl className="divide-y divide-slate-100">
                  <DetailRow
                    label="Application Deadline"
                    value={formatDate(opportunity.deadline)}
                  />

                  <DetailRow
                    label="Last Verified"
                    value={formatDate(opportunity.last_verified)}
                  />

                  <DetailRow
                    label="Official Source"
                    value={opportunity.official_source}
                  />
                </dl>

                <div className="mt-5 rounded-lg border border-amber-100 bg-amber-50 p-4">
                  <p className="text-sm leading-6 text-amber-900">
                    Application deadlines and eligibility conditions may change.
                    Verify the latest information with the official provider before applying.
                  </p>
                </div>
              </Section>
            </section>

            {/* Official Application */}
            <section className="rounded-xl border border-indigo-100 bg-indigo-50 p-6 shadow-sm sm:p-8">
              <h2 className="text-lg font-bold text-slate-900">
                Ready to Apply?
              </h2>

              <p className="mt-2 text-sm leading-6 text-slate-600">
                Visit the official provider website to review the current
                application instructions and submit your application.
              </p>

              <div className="mt-5 flex flex-wrap gap-3">
                {opportunity.application_url ? (
                  <a
                    href={opportunity.application_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center rounded-lg bg-indigo-600 px-6 py-3 text-sm font-semibold text-white transition hover:bg-indigo-700"
                  >
                    Visit Application Portal ↗
                  </a>
                ) : (
                  <p className="rounded-lg border border-slate-200 bg-white px-4 py-3 text-sm text-slate-600">
                    Application link is not currently available.
                  </p>
                )}

                {opportunity.source_url && (
                  <a
                    href={opportunity.source_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center rounded-lg border border-indigo-200 bg-white px-5 py-3 text-sm font-semibold text-indigo-700 transition hover:bg-indigo-100"
                  >
                    View Official Source ↗
                  </a>
                )}
              </div>
            </section>

            {/* Disclaimer */}
            <p className="rounded-lg border border-slate-200 bg-white px-4 py-4 text-xs leading-6 text-slate-500">
              SchemeSync provides opportunity information and profile-based
              recommendations for guidance. Eligibility and match scores do not
              guarantee application approval. Final decisions are made by the
              respective providers. Always check the official portal for the
              latest requirements.
            </p>
          </div>
        )}
      </main>
    </div>
  );
}
