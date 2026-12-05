
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import Header from "../components/Header";
import { myDashboard } from "../services/personalizationApi";
import { getUserId } from "../lib/userStore";
import { getStudentName } from "../lib/studentStore";
import { loadRecommendations } from "../lib/recommendationStore";
import type { TrackedOpportunity, RecommendationItem } from "../types";

const TYPE_LABELS: Record<string, string> = {
  scholarship: "Scholarship",
  education_loan: "Education Loan",
  government_scheme: "Government Scheme",
  fellowship: "Fellowship",
  grant: "Grant",
};

function dashboardStats(items: TrackedOpportunity[]) {
  return {
    total: items.length,
    inProgress: items.filter(
      (item) => item.status === "interested" || item.status === "applied"
    ).length,
    tracking: items.filter((item) => item.tracking_enabled).length,
    urgent: items.filter(
      (item) =>
        item.deadline_bucket === "today" ||
        item.deadline_bucket === "urgent"
    ).length,
  };
}

function formatDate(value: string | null) {
  if (!value) return "Not specified";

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
  const potentiallyEligible =
    item.eligibility_status === "potentially_eligible";

  return (
    <article className="flex flex-col rounded-xl border border-slate-200 bg-white p-5 shadow-sm transition hover:shadow-md">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <span className="text-xs font-semibold uppercase tracking-wide text-indigo-600">
            {TYPE_LABELS[item.type] ?? item.type}
          </span>

          <h3 className="mt-2 text-base font-bold text-slate-900">
            {item.name}
          </h3>

          <p className="mt-1 text-sm text-slate-500">
            {item.provider}
          </p>
        </div>

        <div className="shrink-0 text-right">
          <p className="text-xl font-bold text-indigo-700">
            {item.match_score}%
          </p>
          <p className="text-xs text-slate-500">Match</p>
        </div>
      </div>

      <div className="mt-4">
        {eligible && (
          <span className="rounded-full bg-green-50 px-3 py-1 text-xs font-medium text-green-700">
            Eligible
          </span>
        )}

        {potentiallyEligible && (
          <span className="rounded-full bg-amber-50 px-3 py-1 text-xs font-medium text-amber-700">
            Potentially Eligible
          </span>
        )}

        {!eligible && !potentiallyEligible && (
          <span className="rounded-full bg-slate-100 px-3 py-1 text-xs font-medium text-slate-600">
            Not Eligible
          </span>
        )}
      </div>

      {item.benefit && (
        <p className="mt-3 text-sm leading-6 text-slate-600">
          <span className="font-semibold text-slate-800">
            Benefit:{" "}
          </span>
          {item.benefit}
        </p>
      )}

      {item.matched_criteria.length > 0 && (
        <p className="mt-3 text-xs text-slate-500">
          {item.matched_criteria.length} matching criteria identified
        </p>
      )}

      <p className="mt-2 text-xs text-slate-500">
        Deadline: {formatDate(item.deadline)}
      </p>

      <div className="mt-auto flex flex-wrap gap-2 pt-5">
        <Link
          to={`/opportunities/${item.opportunity_id}`}
          className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700"
        >
          View Details
        </Link>

        {item.application_url && (
          <a
            href={item.application_url}
            target="_blank"
            rel="noopener noreferrer"
            className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50"
          >
            Official Source
          </a>
        )}
      </div>
    </article>
  );
}

export default function HomePage() {
  const userId = getUserId();
  const stored = loadRecommendations();
  const recommendations = stored?.recommendations ?? [];

  const studentName = getStudentName() || "Student";

  const [stats, setStats] = useState<ReturnType<typeof dashboardStats> | null>(
    null
  );

  useEffect(() => {
    if (!userId) return;

    let mounted = true;

    myDashboard(userId)
      .then((data) => {
        if (mounted) {
          setStats(dashboardStats(data.items));
        }
      })
      .catch(() => {
        if (mounted) setStats(null);
      });

    return () => {
      mounted = false;
    };
  }, [userId]);

  const topRecommendations = recommendations.slice(0, 3);

  if (!userId || !stored) {
    return (
      <div className="min-h-screen bg-slate-50">
        <Header />

        <main className="mx-auto max-w-4xl px-4 py-20 text-center">
          <h1 className="text-3xl font-bold text-slate-900">
            Welcome to your Dashboard
          </h1>

          <p className="mt-4 text-slate-600">
            Create your student profile to discover personalized scholarships,
            education loans and government schemes.
          </p>

          <Link
            to="/profile"
            className="mt-8 inline-block rounded-lg bg-indigo-600 px-6 py-3 font-semibold text-white hover:bg-indigo-700"
          >
            Create Your Profile
          </Link>
        </main>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-slate-50">
      <Header />

      <main className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">

        {/* Dashboard Welcome */}
        <section className="rounded-2xl bg-gradient-to-r from-indigo-700 to-indigo-600 px-6 py-8 text-white shadow-sm sm:px-9">
          <p className="text-sm font-medium text-indigo-100">
            STUDENT DASHBOARD
          </p>

          <h1 className="mt-3 text-3xl font-bold">
            Welcome, {studentName}!
          </h1>

          <p className="mt-3 max-w-2xl text-sm leading-6 text-indigo-100">
            Explore educational funding opportunities selected using your
            student profile. Review eligibility and prepare your applications.
          </p>

          <div className="mt-6 flex flex-wrap gap-3">
            <Link
              to="/profile"
              className="rounded-lg bg-white px-5 py-2.5 text-sm font-semibold text-indigo-700 hover:bg-indigo-50"
            >
              View Profile
            </Link>

            <Link
              to="/chat"
              className="rounded-lg border border-indigo-300 px-5 py-2.5 text-sm font-semibold text-white hover:bg-indigo-600"
            >
              Ask SchemeSync
            </Link>
          </div>
        </section>

        {/* Statistics */}
        <section className="mt-8">
          <div className="mb-4">
            <h2 className="text-lg font-bold text-slate-900">
              Application Overview
            </h2>
            <p className="mt-1 text-sm text-slate-500">
              Your saved opportunities and application progress.
            </p>
          </div>

          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {[
              {
                label: "Saved Opportunities",
                value: stats?.total ?? 0,
                color: "text-indigo-700",
              },
              {
                label: "In Progress",
                value: stats?.inProgress ?? 0,
                color: "text-blue-700",
              },
              {
                label: "Tracking",
                value: stats?.tracking ?? 0,
                color: "text-violet-700",
              },
              {
                label: "Urgent Deadlines",
                value: stats?.urgent ?? 0,
                color: "text-amber-700",
              },
            ].map((item) => (
              <div
                key={item.label}
                className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm"
              >
                <p className="text-sm text-slate-500">
                  {item.label}
                </p>
                <p className={`mt-2 text-3xl font-bold ${item.color}`}>
                  {item.value}
                </p>
              </div>
            ))}
          </div>
        </section>

        {/* Recommendations */}
        <section className="mt-10">
          <div className="flex flex-wrap items-end justify-between gap-3">
            <div>
              <h2 className="text-xl font-bold text-slate-900">
                Recommended for You
              </h2>
              <p className="mt-1 text-sm text-slate-500">
                Opportunities matched with your student profile.
              </p>
            </div>

            <Link
              to="/recommendations"
              className="text-sm font-semibold text-indigo-600 hover:text-indigo-800"
            >
              View All Recommendations →
            </Link>
          </div>

          {topRecommendations.length > 0 ? (
            <div className="mt-5 grid gap-5 lg:grid-cols-3">
              {topRecommendations.map((item) => (
                <RecommendationCard
                  key={item.opportunity_id}
                  item={item}
                />
              ))}
            </div>
          ) : (
            <div className="mt-5 rounded-xl border border-slate-200 bg-white p-8 text-center">
              <h3 className="font-semibold text-slate-800">
                No recommendations available yet
              </h3>
              <p className="mt-2 text-sm text-slate-500">
                Update your profile to explore more relevant opportunities.
              </p>
              <Link
                to="/profile"
                className="mt-4 inline-block text-sm font-semibold text-indigo-600 hover:underline"
              >
                Update Profile
              </Link>
            </div>
          )}
        </section>

        {/* Quick Actions */}
        <section className="mt-10">
          <h2 className="text-xl font-bold text-slate-900">
            Explore SchemeSync
          </h2>

          <div className="mt-5 grid gap-4 sm:grid-cols-3">
            {[
              {
                title: "Explore Opportunities",
                description: "Browse available scholarships and schemes.",
                link: "/opportunities",
                action: "Explore",
              },
              {
                title: "Application Tracker",
                description: "Manage your saved and ongoing applications.",
                link: "/tracker",
                action: "Open Tracker",
              },
              {
                title: "AI Student Assistant",
                description: "Get answers to your education funding questions.",
                link: "/chat",
                action: "Start Chat",
              },
            ].map((item) => (
              <Link
                key={item.title}
                to={item.link}
                className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm transition hover:-translate-y-1 hover:shadow-md"
              >
                <h3 className="font-semibold text-slate-900">
                  {item.title}
                </h3>

                <p className="mt-2 text-sm leading-6 text-slate-500">
                  {item.description}
                </p>

                <p className="mt-5 text-sm font-semibold text-indigo-600">
                  {item.action} →
                </p>
              </Link>
            ))}
          </div>
        </section>

        {/* Disclaimer */}
        <p className="mt-10 rounded-lg border border-slate-200 bg-white px-4 py-3 text-xs leading-5 text-slate-500">
          Recommendations are based on the profile information and eligibility
          criteria available in our database. Match scores indicate
          recommendation strength, not approval probability. Always verify
          current eligibility and deadlines with the official provider.
        </p>
      </main>
    </div>
  );
}
