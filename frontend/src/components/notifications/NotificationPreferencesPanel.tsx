/// Notification preferences form (Phase 7).

import { useEffect, useState } from "react";
import type { NotificationPreferences, NotificationPreferencesUpdate } from "../../types";
import {
  getNotificationPreferences,
  updateNotificationPreferences,
} from "../../services/personalizationApi";

function Toggle({
  label,
  description,
  checked,
  onChange,
}: {
  label: string;
  description?: string;
  checked: boolean;
  onChange: (next: boolean) => void;
}) {
  return (
    <label className="flex items-start justify-between gap-4 py-2">
      <span>
        <span className="block text-sm font-medium text-slate-800">{label}</span>
        {description && <span className="block text-xs text-slate-500">{description}</span>}
      </span>
      <button
        type="button"
        role="switch"
        aria-checked={checked}
        aria-label={label}
        onClick={() => onChange(!checked)}
        className={`relative inline-flex h-6 w-11 shrink-0 items-center rounded-full transition-colors ${
          checked ? "bg-indigo-600" : "bg-slate-300"
        }`}
      >
        <span
          className={`inline-block h-4 w-4 transform rounded-full bg-white shadow transition-transform ${
            checked ? "translate-x-6" : "translate-x-1"
          }`}
        />
      </button>
    </label>
  );
}

export default function NotificationPreferencesPanel({
  userId,
}: {
  userId: number;
}) {
  const [prefs, setPrefs] = useState<NotificationPreferences | null>(null);
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    getNotificationPreferences(userId)
      .then(setPrefs)
      .catch(() => setError("Could not load preferences."));
  }, [userId]);

  function update(patch: NotificationPreferencesUpdate) {
    setPrefs((prev) => (prev ? { ...prev, ...patch } : prev));
    setSaved(false);
  }

  async function save() {
    if (!prefs) return;
    setSaving(true);
    setError(null);
    try {
      const updated = await updateNotificationPreferences(userId, prefs);
      setPrefs(updated);
      setSaved(true);
    } catch {
      setError("Could not save preferences.");
    } finally {
      setSaving(false);
    }
  }

  if (!prefs) {
    return <p className="text-sm text-slate-500">{error ?? "Loading preferences…"}</p>;
  }

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
      <h3 className="text-lg font-semibold text-slate-900">Notification preferences</h3>
      <p className="mt-1 text-sm text-slate-600">
        Choose which updates you want to receive. In-app notifications are free;
        email requires your consent and configured service.
      </p>

      <div className="mt-4 divide-y divide-slate-100">
        <Toggle
          label="New match alerts"
          description="Get notified when a verified opportunity matches your profile."
          checked={prefs.new_matches}
          onChange={(value) => update({ new_matches: value })}
        />
        <Toggle
          label="Deadline reminders"
          description="Reminders before a tracked opportunity closes."
          checked={prefs.deadline_reminders}
          onChange={(value) => update({ deadline_reminders: value })}
        />
        <Toggle
          label="Deadline changes"
          checked={prefs.deadline_changes}
          onChange={(value) => update({ deadline_changes: value })}
        />
        <Toggle
          label="Eligibility changes"
          checked={prefs.eligibility_changes}
          onChange={(value) => update({ eligibility_changes: value })}
        />
        <Toggle
          label="Benefit updates"
          checked={prefs.benefit_changes}
          onChange={(value) => update({ benefit_changes: value })}
        />
        <Toggle
          label="Opportunity updates"
          checked={prefs.opportunity_updates}
          onChange={(value) => update({ opportunity_updates: value })}
        />
        <Toggle
          label="Expired opportunities"
          description="Let me know when a saved or tracked opportunity closes."
          checked={prefs.expired_opportunities}
          onChange={(value) => update({ expired_opportunities: value })}
        />
      </div>

      <div className="mt-4 border-t border-slate-200 pt-4">
        <h4 className="text-sm font-semibold text-slate-800">Delivery</h4>
        <div className="mt-1">
          <Toggle
            label="Email delivery"
            description="Send a copy by email. Only active when email is configured."
            checked={prefs.email_enabled}
            onChange={(value) => update({ email_enabled: value })}
          />
        </div>
        <Toggle
          label="Quiet hours"
          description="Do not email outside these times (critical alerts still arrive)."
          checked={prefs.quiet_hours_enabled}
          onChange={(value) => update({ quiet_hours_enabled: value })}
        />
        {prefs.quiet_hours_enabled && (
          <div className="mt-2 flex items-center gap-2">
            <input
              type="time"
              aria-label="Quiet hours start"
              value={prefs.quiet_hours_start}
              onChange={(event) => update({ quiet_hours_start: event.target.value })}
              className="rounded-md border border-slate-300 px-2 py-1 text-sm"
            />
            <span className="text-sm text-slate-500">to</span>
            <input
              type="time"
              aria-label="Quiet hours end"
              value={prefs.quiet_hours_end}
              onChange={(event) => update({ quiet_hours_end: event.target.value })}
              className="rounded-md border border-slate-300 px-2 py-1 text-sm"
            />
          </div>
        )}
      </div>

      <div className="mt-4 flex items-center gap-3">
        <button
          type="button"
          onClick={save}
          disabled={saving}
          className="rounded-md bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-60"
        >
          {saving ? "Saving…" : "Save preferences"}
        </button>
        {saved && <span className="text-sm text-green-600">Saved.</span>}
        {error && <span className="text-sm text-red-600">{error}</span>}
      </div>
    </div>
  );
}