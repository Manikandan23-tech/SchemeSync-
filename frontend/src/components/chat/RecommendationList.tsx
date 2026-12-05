import { Link } from "react-router-dom";
import type { RecommendationItem } from "../../types";
import RecommendationCard from "./RecommendationCard";

export default function RecommendationList({
  recommendations,
  total,
}: {
  recommendations: RecommendationItem[];
  total: number;
}) {
  return (
    <div className="mt-4">
      <div className="grid gap-3">
        {recommendations.map((item) => (
          <RecommendationCard key={item.opportunity_id} item={item} />
        ))}
      </div>
      <p className="mt-3 text-xs text-slate-500">
        Showing {recommendations.length} of {total} matches.{" "}
        <Link to="/recommendations" className="font-medium text-indigo-600 hover:underline">
          View all on the Recommendations page
        </Link>
        .
      </p>
    </div>
  );
}