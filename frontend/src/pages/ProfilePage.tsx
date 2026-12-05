
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import Header from "../components/Header";
import {
  loadProfile,
  storeProfile,
  storeRecommendations,
} from "../lib/recommendationStore";
import { getUserId, setUserId } from "../lib/userStore";
import { getStudentName, storeStudentName } from "../lib/studentStore";
import {
  createProfile,
  getRecommendations,
  updateProfile,
} from "../services/api";
import type { Profile } from "../types";

const EDUCATION_LEVELS = [
  "Secondary",
  "Undergraduate",
  "Postgraduate",
  "Doctoral",
  "Diploma",
  "ITI",
];

const CATEGORIES = [
  "General",
  "SC",
  "ST",
  "BC",
  "MBC",
  "DNC",
  "OBC",
  "Minority",
];

const GENDERS = ["Female", "Male", "Other"];
const INSTITUTION_TYPES = ["Private", "Government", "Government-aided"];
const RURAL_URBAN = ["Urban", "Rural"];

function inputClasses(): string {
  return "mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500";
}

function Field({
  label,
  children,
}: {
  label: string;
  children: React.ReactNode;
}) {
  return (
    <label className="block text-sm font-medium text-slate-700">
      {label}
      {children}
    </label>
  );
}

export default function ProfilePage() {
  const navigate = useNavigate();
  const saved = loadProfile();

  const [form, setForm] = useState<Record<string, string>>({
    name: getStudentName(),
    age: saved?.age?.toString() ?? "",
    state: saved?.state ?? "",
    district: saved?.district ?? "",
    gender: saved?.gender ?? "",
    category: saved?.category ?? "",
    education_level: saved?.education_level ?? "",
    course: saved?.course ?? "",
    institution_type: saved?.institution_type ?? "",
    current_year: saved?.current_year?.toString() ?? "",
    percentage: saved?.percentage?.toString() ?? "",
    annual_income: saved?.annual_income?.toString() ?? "",
    rural_urban: saved?.rural_urban ?? "",
  });

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  function setField(key: string, value: string): void {
    setForm((previous) => ({ ...previous, [key]: value }));
  }

  async function handleSubmit(
    event: React.FormEvent
  ): Promise<void> {
    event.preventDefault();
    setError(null);

    const studentName = form.name.trim();

    if (!studentName) {
      setError("Please enter your full name.");
      return;
    }

    setLoading(true);

    const profile: Partial<Profile> = {};

    const setNumber = (key: keyof Profile, value: string): void => {
      if (value !== "") {
        profile[key] = Number(value) as never;
      }
    };

    const setString = (key: keyof Profile, value: string): void => {
      if (value.trim() !== "") {
        profile[key] = value.trim() as never;
      }
    };

    setNumber("age", form.age);
    setString("state", form.state);
    setString("district", form.district);
    setString("gender", form.gender);
    setString("category", form.category);
    setString("education_level", form.education_level);
    setString("course", form.course);
    setString("institution_type", form.institution_type);
    setNumber("current_year", form.current_year);
    setNumber("percentage", form.percentage);
    setNumber("annual_income", form.annual_income);
    setString("rural_urban", form.rural_urban);

    try {
      const response = await getRecommendations(profile);

      storeRecommendations(response);
      storeProfile(profile);
      storeStudentName(studentName);

      // Establish or refresh the user identity for tracking
      // and notifications. This does not affect recommendations.
      try {
        const existingId = getUserId();

        if (existingId) {
          await updateProfile(existingId, profile);
        } else {
          const savedProfile = await createProfile(profile);
          setUserId(savedProfile.id ?? existingId);
        }
      } catch {
        // Keep the core recommendation flow working
        // if personalisation services are unavailable.
      }

      navigate("/dashboard");
    } catch {
      setError(
        "We couldn't calculate your recommendations right now. Please try again."
      );
      setLoading(false);
    }
  }

  return (
    <div className="min-h-screen bg-slate-50">
      <Header />

      <main className="mx-auto max-w-3xl px-4 py-10">
        <h1 className="text-2xl font-bold text-slate-900">
          Your Profile
        </h1>

        <p className="mt-2 text-sm text-slate-600">
          Tell us about yourself and your academic background. We'll
          find scholarships, education loans and government schemes
          that match your profile.
        </p>

        {error && (
          <p className="mt-4 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
            {error}
          </p>
        )}

        <form
          onSubmit={handleSubmit}
          className="mt-6 space-y-5 rounded-xl border border-slate-200 bg-white p-6 shadow-sm"
        >
          <div className="grid gap-5 sm:grid-cols-2">
            <Field label="Full Name *">
              <input
                type="text"
                required
                maxLength={100}
                className={inputClasses()}
                value={form.name}
                onChange={(e) => setField("name", e.target.value)}
                placeholder="Enter your full name"
              />
            </Field>

            <Field label="Age">
              <input
                type="number"
                min={0}
                max={120}
                className={inputClasses()}
                value={form.age}
                onChange={(e) => setField("age", e.target.value)}
                placeholder="e.g. 21"
              />
            </Field>

            <Field label="State">
              <input
                type="text"
                className={inputClasses()}
                value={form.state}
                onChange={(e) => setField("state", e.target.value)}
                placeholder="e.g. Tamil Nadu"
              />
            </Field>

            <Field label="District">
              <input
                type="text"
                className={inputClasses()}
                value={form.district}
                onChange={(e) => setField("district", e.target.value)}
                placeholder="e.g. Coimbatore"
              />
            </Field>

            <Field label="Gender">
              <select
                className={inputClasses()}
                value={form.gender}
                onChange={(e) => setField("gender", e.target.value)}
              >
                <option value="">Select...</option>
                {GENDERS.map((gender) => (
                  <option key={gender} value={gender}>
                    {gender}
                  </option>
                ))}
              </select>
            </Field>

            <Field label="Category">
              <select
                className={inputClasses()}
                value={form.category}
                onChange={(e) => setField("category", e.target.value)}
              >
                <option value="">Select...</option>
                {CATEGORIES.map((category) => (
                  <option key={category} value={category}>
                    {category}
                  </option>
                ))}
              </select>
            </Field>

            <Field label="Education Level">
              <select
                className={inputClasses()}
                value={form.education_level}
                onChange={(e) => setField("education_level", e.target.value)}
              >
                <option value="">Select...</option>
                {EDUCATION_LEVELS.map((level) => (
                  <option key={level} value={level}>
                    {level}
                  </option>
                ))}
              </select>
            </Field>

            <Field label="Course / Field of Study">
              <input
                type="text"
                className={inputClasses()}
                value={form.course}
                onChange={(e) => setField("course", e.target.value)}
                placeholder="e.g. MSc Data Analytics"
              />
            </Field>

            <Field label="Institution Type">
              <select
                className={inputClasses()}
                value={form.institution_type}
                onChange={(e) => setField("institution_type", e.target.value)}
              >
                <option value="">Select...</option>
                {INSTITUTION_TYPES.map((type) => (
                  <option key={type} value={type}>
                    {type}
                  </option>
                ))}
              </select>
            </Field>

            <Field label="Current Year (if applicable)">
              <input
                type="number"
                min={1}
                max={10}
                className={inputClasses()}
                value={form.current_year}
                onChange={(e) => setField("current_year", e.target.value)}
                placeholder="e.g. 2"
              />
            </Field>

            <Field label="Percentage in Previous Qualification">
              <input
                type="number"
                min={0}
                max={100}
                className={inputClasses()}
                value={form.percentage}
                onChange={(e) => setField("percentage", e.target.value)}
                placeholder="e.g. 82"
              />
            </Field>

            <Field label="Annual Family Income (₹)">
              <input
                type="number"
                min={0}
                className={inputClasses()}
                value={form.annual_income}
                onChange={(e) => setField("annual_income", e.target.value)}
                placeholder="e.g. 250000"
              />
            </Field>

            <Field label="Area">
              <select
                className={inputClasses()}
                value={form.rural_urban}
                onChange={(e) => setField("rural_urban", e.target.value)}
              >
                <option value="">Select...</option>
                {RURAL_URBAN.map((area) => (
                  <option key={area} value={area}>
                    {area}
                  </option>
                ))}
              </select>
            </Field>
          </div>

          <div className="flex items-center justify-between border-t border-slate-200 pt-5">
            <p className="text-xs text-slate-500">
              Your name is used for your dashboard greeting. Your
              academic details are used to find matching opportunities.
            </p>

            <button
              type="submit"
              disabled={loading}
              className="rounded-lg bg-indigo-600 px-6 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-60"
            >
              {loading ? "Finding opportunities..." : "Find Opportunities"}
            </button>
          </div>
        </form>
      </main>
    </div>
  );
}
