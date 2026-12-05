import type { Requirement } from "../../types";

const TYPE_LABELS: Record<string, string> = {
  scholarship: "Scholarship",
  education_loan: "Education Loan",
  government_scheme: "Government Scheme",
  fellowship: "Fellowship",
  grant: "Grant",
};

const PURPOSE_LABELS: Record<string, string> = {
  research: "Research",
  tuition_fees: "Tuition / fees",
  higher_education: "Higher education",
};

export default function RequirementSummary({ requirement }: { requirement: Requirement }) {
  const types = requirement.opportunity_types ?? [];

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
      <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-500">
        Your Request
      </h2>
      <ul className="mt-3 space-y-2 text-sm">
        <li className="flex items-center justify-between gap-2">
          <span className="text-slate-500">Type</span>
          <span className="max-w-[60%] truncate text-right font-medium text-slate-900">
            {types.length === 0
              ? "Not set"
              : types.length === 1
                ? (TYPE_LABELS[types[0]] ?? types[0])
                : types.map((t) => TYPE_LABELS[t] ?? t).join(", ")}
          </span>
        </li>
        <li className="flex items-center justify-between gap-2">
          <span className="text-slate-500">Purpose</span>
          <span className="max-w-[60%] truncate text-right font-medium text-slate-900">
            {requirement.purpose
              ? (PURPOSE_LABELS[requirement.purpose] ?? requirement.purpose)
              : "Not set"}
          </span>
        </li>
        <li className="flex items-center justify-between gap-2">
          <span className="text-slate-500">Destination</span>
          <span className="max-w-[60%] truncate text-right font-medium text-slate-900">
            {requirement.study_destination
              ? requirement.study_destination.charAt(0).toUpperCase() +
                requirement.study_destination.slice(1)
              : "Not set"}
          </span>
        </li>
      </ul>
    </div>
  );
}