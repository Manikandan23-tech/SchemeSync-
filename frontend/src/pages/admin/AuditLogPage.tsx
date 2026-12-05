import { useEffect, useState } from "react";
import { getAuditLog } from "../../services/adminApi";
import { useAdminError } from "./AdminLayout";
import type { AuditEntry } from "../../types/admin";

export default function AuditLogPage() {
  const [logs, setLogs] = useState<AuditEntry[]>([]);
  const { error, report } = useAdminError();

  useEffect(() => {
    getAuditLog()
      .then(setLogs)
      .catch((err) => report(err, "Could not load the audit log."));
  }, []);

  return (
    <div>
      <h1 className="text-xl font-bold text-slate-900">Audit Log</h1>
      <p className="mt-1 text-sm text-slate-600">
        Immutable record of admin and monitoring actions.
      </p>

      {error && (
        <div className="mt-4 rounded-md bg-red-50 px-4 py-2 text-sm text-red-700">
          {error}
        </div>
      )}

      <div className="mt-6 overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase text-slate-500">
            <tr>
              <th className="px-4 py-2">Time</th>
              <th className="px-4 py-2">Action</th>
              <th className="px-4 py-2">Actor</th>
              <th className="px-4 py-2">References</th>
              <th className="px-4 py-2">Details</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {logs.map((entry) => (
              <tr key={entry.id} className="align-top">
                <td className="whitespace-nowrap px-4 py-2 text-xs text-slate-500">
                  {new Date(entry.created_at).toLocaleString()}
                </td>
                <td className="px-4 py-2">
                  <span className="rounded-full bg-indigo-50 px-2 py-0.5 text-xs font-medium text-indigo-700">
                    {entry.action}
                  </span>
                </td>
                <td className="px-4 py-2 text-xs text-slate-600">
                  {entry.admin_id || "system"}
                </td>
                <td className="px-4 py-2 text-xs text-slate-600">
                  {[
                    entry.opportunity_id && `opp #${entry.opportunity_id}`,
                    entry.discovery_id && `disc #${entry.discovery_id}`,
                    entry.source_id && `src #${entry.source_id}`,
                    entry.change_id && `chg #${entry.change_id}`,
                  ]
                    .filter(Boolean)
                    .join(", ") || "—"}
                </td>
                <td className="px-4 py-2 text-xs text-slate-500">
                  <pre className="max-w-md overflow-auto whitespace-pre-wrap">
                    {JSON.stringify(entry.details)}
                  </pre>
                </td>
              </tr>
            ))}
            {logs.length === 0 && (
              <tr>
                <td colSpan={5} className="px-4 py-8 text-center text-slate-400">
                  No audit entries yet.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}