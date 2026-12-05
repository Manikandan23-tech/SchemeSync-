import type { Profile } from "../../types";

const ROW_ORDER = [
  { field: "education_level", label: "Education" },
  { field: "course", label: "Course" },
  { field: "state", label: "State" },
  { field: "annual_income", label: "Income" },
  { field: "percentage", label: "Percentage" },
  { field: "category", label: "Category" },
  { field: "institution_type", label: "Institution Type" },
  { field: "age", label: "Age" },
  { field: "district", label: "District" },
  { field: "gender", label: "Gender" },
] as const;

function formatIncome(value: number): string {
  if (value >= 100000 && value % 100000 === 0) {
    return `₹${value / 100000} lakh`;
  }
  return `₹${value.toLocaleString("en-IN")}`;
}

function formatValue(field: string, value: string | number): string {
  if (field === "annual_income") return formatIncome(Number(value));
  return String(value);
}

export default function ProfileSummary({ profile }: { profile: Partial<Profile> }) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
      <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-500">
        Your Profile
      </h2>
      <ul className="mt-3 space-y-2">
        {ROW_ORDER.map(({ field, label }) => {
          const value = profile[field];
          if (value === null || value === undefined || value === "") {
            return (
              <li key={field} className="flex items-center justify-between text-sm">
                <span className="text-slate-500">{label}</span>
                <span className="text-xs text-slate-400">Not provided</span>
              </li>
            );
          }
          return (
            <li key={field} className="flex items-center justify-between gap-2 text-sm">
              <span className="text-slate-700">
                <span className="text-green-600">✓</span> {label}
              </span>
              <span className="max-w-[55%] truncate font-medium text-slate-900">
                {formatValue(field, value)}
              </span>
            </li>
          );
        })}
      </ul>
    </div>
  );
}