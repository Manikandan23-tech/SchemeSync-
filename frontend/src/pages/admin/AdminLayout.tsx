import { useEffect, useState } from "react";
import { Link, NavLink, Outlet } from "react-router-dom";
import {
  clearAdminKey,
  getAdminKey,
  getSummary,
  isForbidden,
  setAdminKey,
} from "../../services/adminApi";
import type { AdminSummary } from "../../types/admin";

const navLinkClasses = ({ isActive }: { isActive: boolean }): string =>
  `rounded-md px-3 py-1.5 text-sm font-medium transition-colors ${
    isActive
      ? "bg-indigo-50 text-indigo-700"
      : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
  }`;

export default function AdminLayout() {
  const [keyInput, setKeyInput] = useState(getAdminKey());
  const [saved, setSaved] = useState(Boolean(getAdminKey()));
  const [summary, setSummary] = useState<AdminSummary | null>(null);

  const refreshSummary = () => {
    if (!getAdminKey()) {
      setSummary(null);
      return;
    }
    getSummary()
      .then(setSummary)
      .catch(() => setSummary(null));
  };

  useEffect(refreshSummary, []);

  const saveKey = () => {
    setAdminKey(keyInput);
    setSaved(true);
    refreshSummary();
  };

  const logout = () => {
    clearAdminKey();
    setSaved(false);
    setKeyInput("");
    setSummary(null);
  };

  return (
    <div className="min-h-screen bg-slate-100">
      <header className="bg-slate-900 text-white shadow">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-4 py-3">
          <div className="flex items-center gap-4">
            <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-500 text-sm font-bold text-white">
              AD
            </span>
            <span className="font-semibold">Admin Console</span>
            <Link
              to="/"
              className="rounded border border-white/20 px-2 py-1 text-xs text-slate-200 hover:bg-white/10"
            >
              Back to site
            </Link>
          </div>
          {saved ? (
            <div className="flex items-center gap-3">
              {summary && (
                <span className="hidden text-xs text-slate-300 sm:inline">
                  {summary.opportunities.published} published ·{" "}
                  {summary.discoveries.pending + summary.discoveries.review_required +
                    summary.discoveries.duplicate_review} discoveries ·{" "}
                  {summary.changes.pending_review} changes
                </span>
              )}
              <button
                onClick={logout}
                className="rounded bg-white/10 px-2 py-1 text-xs hover:bg-white/20"
              >
                Sign out
              </button>
            </div>
          ) : (
            <form
              className="flex items-center gap-2"
              onSubmit={(e) => {
                e.preventDefault();
                saveKey();
              }}
            >
              <input
                type="password"
                value={keyInput}
                onChange={(e) => setKeyInput(e.target.value)}
                placeholder="Admin API key"
                className="rounded border border-slate-600 bg-slate-800 px-2 py-1 text-sm text-white placeholder:text-slate-500"
              />
              <button
                type="submit"
                className="rounded bg-indigo-500 px-3 py-1 text-sm font-medium hover:bg-indigo-600"
              >
                Unlock
              </button>
            </form>
          )}
        </div>
      </header>

      <nav className="mx-auto flex max-w-6xl gap-2 px-4 py-4">
        <NavLink to="/admin" className={navLinkClasses} end>
          Summary
        </NavLink>
        <NavLink to="/admin/sources" className={navLinkClasses}>
          Sources
        </NavLink>
        <NavLink to="/admin/discoveries" className={navLinkClasses}>
          Discoveries
        </NavLink>
        <NavLink to="/admin/changes" className={navLinkClasses}>
          Changes
        </NavLink>
        <NavLink to="/admin/audit" className={navLinkClasses}>
          Audit Log
        </NavLink>
      </nav>

      <main className="mx-auto max-w-6xl px-4 pb-16">
        {saved ? (
          <Outlet />
        ) : (
          <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-slate-600 shadow-sm">
            Enter the admin API key above to access the console.
          </div>
        )}
      </main>
    </div>
  );
}

export function useAdminError() {
  const [error, setError] = useState<string | null>(null);
  const report = (err: unknown, fallback = "Request failed.") => {
    if (isForbidden(err)) {
      setError("Invalid or missing admin key.");
    } else {
      const detail =
        err && typeof err === "object" && "response" in err
          ? (err as { response?: { data?: { detail?: string } } }).response?.data
              ?.detail
          : null;
      setError(detail || fallback);
    }
  };
  return { error, setError, report };
}