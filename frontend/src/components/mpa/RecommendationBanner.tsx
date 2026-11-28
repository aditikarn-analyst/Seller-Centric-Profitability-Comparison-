import { Info, Trophy } from "lucide-react";
import type { ResearchResponse } from "@/lib/api";

/**
 * Research recommendation banner. Wording is deliberately non-absolute: a result
 * is "based on available verified fee data", never "universally best". When no
 * marketplace has sufficient verified data, this states that explicitly.
 */
export function RecommendationBanner({ data }: { data: ResearchResponse }) {
  const hasWinner = Boolean(data.definitive_winner);
  const singleCandidate = data.definitive_candidates.length === 1;
  // Platforms shown but not eligible for the definitive ranking (reference only).
  const nonDefinitive = data.results.filter((r) => !r.ranking_eligible).map((r) => r.marketplace);

  return (
    <section className="hero-surface overflow-hidden rounded-lg text-primary-foreground shadow-[var(--shadow-card)]">
      <div className="p-5 sm:p-7">
        <div className="flex items-center gap-2 text-xs font-medium uppercase tracking-widest opacity-80">
          <Trophy className="size-4" aria-hidden /> Recommendation (source-verified data)
        </div>
        <h2 className="mt-2 font-display text-2xl font-semibold sm:text-3xl">
          {hasWinner
            ? `Definitive recommendation: ${data.definitive_winner}`
            : "No definitive recommendation"}
        </h2>
        <p className="mt-2 text-sm opacity-90 sm:text-base">{data.recommendation_note}</p>
        {hasWinner && singleCandidate && (
          <p className="mt-2 text-sm opacity-90">
            {data.definitive_winner} is the only marketplace with sufficient publicly verified and
            bounded fee data for a definitive comparison for these inputs. This does{" "}
            <strong>not</strong> claim it is universally the cheapest or most profitable.
          </p>
        )}
        {hasWinner && !singleCandidate && (
          <p className="mt-2 text-sm opacity-90">
            Ranked conservatively across {data.definitive_candidates.length} eligible marketplaces
            whose fee ranges are fully bounded from public data.
          </p>
        )}
        {nonDefinitive.length > 0 && (
          <p className="mt-2 text-xs opacity-75">
            {nonDefinitive.join(" and ")} {nonDefinitive.length > 1 ? "are" : "is"} shown for
            reference but cannot be definitively ranked because some material fee components are not
            publicly verifiable or have open-ended cost ranges.
          </p>
        )}
      </div>

      <div className="flex items-start gap-2 border-t border-white/15 bg-black/15 p-4 text-xs opacity-80 sm:p-5">
        <Info className="mt-0.5 size-4 shrink-0" aria-hidden />
        <p>
          {data.disclaimer} · Fee dataset {data.dataset_version}.
        </p>
      </div>
    </section>
  );
}
