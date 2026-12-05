/// Reusable deadline status chip with bucket-aware label (Phase 7).

import type { DeadlineBucket } from "../../types";

const STYLES: Record<DeadlineBucket, string> = {
  expired: "bg-slate-100 text-slate-500",
  today: "bg-red-100 text-red-700",
  urgent: "bg-orange-100 text-orange-700",
  upcoming_week: "bg-amber-100 text-amber-700",
  upcoming_month: "bg-blue-100 text-blue-700",
  later: "bg-green-100 text-green-700",
};

const ICONS: Record<DeadlineBucket, string> = {
  expired: "✕",
  today: "⚠",
  urgent: "⏰",
  upcoming_week: "🗓",
  upcoming_month: "🗓",
  later: "✓",
};

export default function DeadlineCard({
  bucket,
  label,
  deadline,
}: {
  bucket: DeadlineBucket;
  label?: string;
  deadline?: string | null;
}) {
  const style = STYLES[bucket] ?? STYLES.later;
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-xs font-semibold ${style}`}
      title={deadline ? `Deadline: ${deadline}` : "No deadline set"}
    >
      {ICONS[bucket] ?? ""} {label ?? bucket.replace("_", " ")}
    </span>
  );
}