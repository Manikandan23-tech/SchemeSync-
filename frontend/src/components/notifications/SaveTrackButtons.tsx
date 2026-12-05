/// Save + Track buttons used across opportunity surfaces (Phase 7).

import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  saveOpportunity,
  trackOpportunity,
  unsaveOpportunity,
} from "../../services/personalizationApi";
import { getUserId, setUserId } from "../../lib/userStore";
import { createProfile } from "../../services/api";

export type ActionState = "idle" | "save" | "track" | "saved" | "tracking";

export default function SaveTrackButtons({
  opportunityId,
  initial,
  onChanged,
  compact = false,
}: {
  opportunityId: number;
  initial?: ActionState;
  onChanged?: (state: ActionState) => void;
  compact?: boolean;
}) {
  const [state, setState] = useState<ActionState>(initial ?? "idle");
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);

  useEffect(() => {
    setState(initial ?? "idle");
  }, [initial, opportunityId]);

  async function ensureUser(): Promise<number | null> {
    const current = getUserId();
    if (current) return current;
    try {
      const profile = await createProfile({});
      setUserId(profile.id ?? null);
      return profile.id ?? null;
    } catch {
      return null;
    }
  }

  async function handleSave() {
    if (busy) return;
    setBusy(true);
    setNotice(null);
    try {
      const id = await ensureUser();
      if (!id) {
        setNotice("Create a profile first to save opportunities.");
        return;
      }
      if (state === "idle" || state === "save") {
        await saveOpportunity(id, opportunityId);
        setState("save");
      } else {
        await unsaveOpportunity(id, opportunityId);
        setState("idle");
      }
      onChanged?.(state === "idle" || state === "save" ? "save" : "idle");
    } catch {
      setNotice("Could not update. Please try again.");
    } finally {
      setBusy(false);
    }
  }

  async function handleTrack() {
    if (busy) return;
    setBusy(true);
    setNotice(null);
    try {
      const id = await ensureUser();
      if (!id) {
        setNotice("Create a profile first to track deadlines.");
        return;
      }
      const enabled = state !== "track" && state !== "tracking";
      const result = await trackOpportunity(id, opportunityId, enabled);
      setState(result.tracking_enabled ? "tracking" : "save");
      onChanged?.(result.tracking_enabled ? "tracking" : "save");
    } catch {
      setNotice("Could not update. Please try again.");
    } finally {
      setBusy(false);
    }
  }

  const buttonClass =
    "inline-flex items-center gap-1 rounded-md border px-2.5 py-1 text-xs font-medium transition-colors disabled:opacity-60";

  return (
    <div className="flex items-center gap-2">
      <button
        type="button"
        onClick={handleSave}
        disabled={busy}
        aria-label={state === "save" ? "Unsave this opportunity" : "Save this opportunity"}
        className={`${buttonClass} ${
          state === "save"
            ? "border-indigo-300 bg-indigo-50 text-indigo-700 hover:bg-indigo-100"
            : "border-slate-300 bg-white text-slate-600 hover:bg-slate-50"
        }`}
      >
        {state === "save" ? "✓ Saved" : "Save"}
      </button>
      <button
        type="button"
        onClick={handleTrack}
        disabled={busy}
        aria-label={state === "tracking" ? "Stop tracking deadlines" : "Track deadlines and changes"}
        className={`${buttonClass} ${
          state === "tracking"
            ? "border-amber-300 bg-amber-50 text-amber-700 hover:bg-amber-100"
            : "border-slate-300 bg-white text-slate-600 hover:bg-slate-50"
        }`}
      >
        {state === "tracking" ? "🔔 Tracking" : "Track"}
      </button>
      {notice && <span className="text-xs text-red-600">{notice}</span>}
      {compact && state === "tracking" && (
        <Link
          to="/my-opportunities"
          className="text-xs font-medium text-indigo-600 hover:underline"
        >
          My list
        </Link>
      )}
    </div>
  );
}