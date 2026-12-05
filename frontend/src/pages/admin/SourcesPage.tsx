import { useEffect, useState } from "react";
import {
  checkSource,
  createSource,
  getSources,
  toggleMonitoring,
  updateSource,
} from "../../services/adminApi";
import { useAdminError } from "./AdminLayout";
import type { SourceCreate, SourceRegistry } from "../../types/admin";

const emptyForm: SourceCreate = {
  name: "",
  base_url: "",
  source_type: "html",
  organization: "",
  trust_level: 2,
  crawl_frequency_hours: 24,
  allowed_paths: [],
};

export default function SourcesPage() {
  const [sources, setSources] = useState<SourceRegistry[]>([]);
  const [form, setForm] = useState<SourceCreate>(emptyForm);
  const [busyId, setBusyId] = useState<number | null>(null);
  const { error, setError, report } = useAdminError();

  const load = () => {
    getSources()
      .then(setSources)
      .catch((err) => report(err, "Could not load sources."));
  };

  useEffect(load, []);

  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!form.name.trim() || !form.base_url.trim()) {
      setError("Name and base URL are required.");
      return;
    }
    createSource(form)
      .then(() => {
        setForm(emptyForm);
        setError(null);
        load();
      })
      .catch((err) => report(err, "Could not create source."));
  };

  const runCheck = (id: number) => {
    setBusyId(id);
    setError(null);
    checkSource(id)
      .then(() => load())
      .catch((err) => report(err, "Check failed."))
      .finally(() => setBusyId(null));
  };

  const toggle = (source: SourceRegistry) => {
    setError(null);
    toggleMonitoring(source.id, !source.monitoring_enabled)
      .then(load)
      .catch((err) => report(err, "Could not toggle monitoring."));
  };

  const toggleAllowed = (source: SourceRegistry) => {
    setError(null);
    updateSource(source.id, { allowed: !source.allowed })
      .then(load)
      .catch((err) => report(err, "Could not update source."));
  };

  const input =
    "w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm focus:border-indigo-400 focus:outline-none";

  return (
    <div>
      <h1 className="text-xl font-bold text-slate-900">Monitored Sources</h1>
      <p className="mt-1 text-sm text-slate-600">
        Register official sources to monitor; the discovery pipeline will queue
        new opportunities and changes for review.
      </p>

      {error && (
        <div className="mt-4 rounded-md bg-red-50 px-4 py-2 text-sm text-red-700">
          {error}
        </div>
      )}

      <form
        onSubmit={submit}
        className="mt-6 grid gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-sm sm:grid-cols-2 lg:grid-cols-4"
      >
        <div>
          <label className="mb-1 block text-xs font-medium text-slate-600">Name *</label>
          <input
            className={input}
            value={form.name}
            onChange={(e) => setForm({ ...form, name: e.target.value })}
            placeholder="e.g. Ministry of Education"
          />
        </div>
        <div>
          <label className="mb-1 block text-xs font-medium text-slate-600">Base URL *</label>
          <input
            className={input}
            value={form.base_url}
            onChange={(e) => setForm({ ...form, base_url: e.target.value })}
            placeholder="https://www.education.gov.in"
          />
        </div>
        <div>
          <label className="mb-1 block text-xs font-medium text-slate-600">Organization</label>
          <input
            className={input}
            value={form.organization ?? ""}
            onChange={(e) => setForm({ ...form, organization: e.target.value })}
          />
        </div>
        <div>
          <label className="mb-1 block text-xs font-medium text-slate-600">Source type</label>
          <select
            className={input}
            value={form.source_type}
            onChange={(e) => setForm({ ...form, source_type: e.target.value })}
          >
            <option value="html">HTML site</option>
            <option value="rss">RSS feed</option>
            <option value="sitemap">Sitemap</option>
          </select>
        </div>
        <div>
          <label className="mb-1 block text-xs font-medium text-slate-600">Allowed paths (comma separated)</label>
          <input
            className={input}
            value={(form.allowed_paths ?? []).join(", ")}
            onChange={(e) =>
              setForm({
                ...form,
                allowed_paths: e.target.value
                  .split(",")
                  .map((p) => p.trim())
                  .filter(Boolean),
              })
            }
            placeholder="/schemes, /scholarships"
          />
        </div>
        <div>
          <label className="mb-1 block text-xs font-medium text-slate-600">Check every (hours)</label>
          <input
            type="number"
            min={1}
            className={input}
            value={form.crawl_frequency_hours}
            onChange={(e) =>
              setForm({ ...form, crawl_frequency_hours: Number(e.target.value) })
            }
          />
        </div>
        <div className="flex items-end">
          <button
            type="submit"
            className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700"
          >
            Add source
          </button>
        </div>
      </form>

      <div className="mt-6 overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase text-slate-500">
            <tr>
              <th className="px-4 py-2">Source</th>
              <th className="px-4 py-2">Type</th>
              <th className="px-4 py-2">Health</th>
              <th className="px-4 py-2">Crawl scope</th>
              <th className="px-4 py-2">Discovered / Changed</th>
              <th className="px-4 py-2">Last checked</th>
              <th className="px-4 py-2">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {sources.map((source) => (
              <tr key={source.id} className="align-top">
                <td className="px-4 py-3">
                  <div className="font-semibold text-slate-900">{source.name}</div>
                  <div className="text-xs text-slate-500">{source.base_url}</div>
                  {source.last_error && (
                    <div className="mt-1 text-xs text-red-600" title={source.last_error}>
                      {source.last_error.slice(0, 120)}
                    </div>
                  )}
                </td>
                <td className="px-4 py-3 text-xs text-slate-600">{source.source_type}</td>
                <td className="px-4 py-3">
                  <span
                    className={`inline-block rounded-full px-2 py-0.5 text-xs font-medium ${
                      source.health === "healthy"
                        ? "bg-green-100 text-green-700"
                        : source.health === "degraded"
                          ? "bg-amber-100 text-amber-700"
                          : "bg-red-100 text-red-700"
                    }`}
                  >
                    {source.health}
                    {source.error_count > 0 ? ` (${source.error_count})` : ""}
                  </span>
                </td>
                <td className="px-4 py-3 text-xs text-slate-600">
                  {source.allowed_paths?.length
                    ? source.allowed_paths.join(", ")
                    : "whole site"}
                </td>
                <td className="px-4 py-3 text-xs text-slate-600">
                  {source.docs_discovered} / {source.docs_changed}
                </td>
                <td className="px-4 py-3 text-xs text-slate-600">
                  {source.last_checked ? new Date(source.last_checked).toLocaleString() : "never"}
                </td>
                <td className="px-4 py-3">
                  <div className="flex flex-wrap gap-2">
                    <button
                      onClick={() => runCheck(source.id)}
                      disabled={busyId === source.id}
                      className="rounded border border-indigo-200 bg-indigo-50 px-2 py-1 text-xs font-medium text-indigo-700 hover:bg-indigo-100 disabled:opacity-50"
                    >
                      {busyId === source.id ? "Checking..." : "Check now"}
                    </button>
                    <button
                      onClick={() => toggle(source)}
                      className="rounded border border-slate-200 px-2 py-1 text-xs font-medium text-slate-600 hover:bg-slate-100"
                    >
                      {source.monitoring_enabled ? "Pause" : "Resume"}
                    </button>
                    <button
                      onClick={() => toggleAllowed(source)}
                      className={`rounded border px-2 py-1 text-xs font-medium ${
                        source.allowed
                          ? "border-red-200 text-red-600 hover:bg-red-50"
                          : "border-green-200 text-green-700 hover:bg-green-50"
                      }`}
                    >
                      {source.allowed ? "Disable" : "Enable"}
                    </button>
                  </div>
                </td>
              </tr>
            ))}
            {sources.length === 0 && (
              <tr>
                <td colSpan={7} className="px-4 py-8 text-center text-slate-400">
                  No sources registered yet.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}