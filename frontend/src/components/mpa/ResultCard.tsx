import { useState } from "react";
import { ChevronDown, Crown, ShieldAlert, ShieldCheck, ShieldQuestion } from "lucide-react";
import type { FeeBreakdownItem, ResearchResult } from "@/lib/api";

const STATUS_STYLE: Record<string, string> = {
  COMPLETE: "bg-positive/15 text-positive",
  PARTIAL: "bg-amber-500/15 text-amber-600 dark:text-amber-400",
  UNAVAILABLE: "bg-negative/15 text-negative",
};

const CONF_STYLE: Record<string, string> = {
  VERIFIED: "bg-positive/15 text-positive",
  PARTIALLY_VERIFIED: "bg-amber-500/15 text-amber-600 dark:text-amber-400",
  NOT_PUBLICLY_VERIFIABLE: "bg-negative/15 text-negative",
  ASSUMED: "bg-muted text-muted-foreground",
};

const label = (s: string) =>
  s
    .replace(/_/g, " ")
    .toLowerCase()
    .replace(/\b\w/g, (c) => c.toUpperCase());

function profitText(r: ResearchResult): string {
  const { net_profit_min: lo, net_profit_max: hi } = r;
  if (lo && hi && lo !== hi) return `₹${lo} – ₹${hi}`;
  if (lo && hi && lo === hi) return `₹${lo}`;
  if (!lo && hi) return `up to ₹${hi}`;
  return "—";
}

function totalFeeText(r: ResearchResult): { text: string; openEnded: boolean } {
  if (r.total_fee_min && r.total_fee_max) {
    return {
      text:
        r.total_fee_min === r.total_fee_max
          ? `₹${r.total_fee_min}`
          : `₹${r.total_fee_min}–₹${r.total_fee_max}`,
      openEnded: false,
    };
  }
  if (r.total_fee_min && !r.total_fee_max) {
    return { text: `≥ ₹${r.total_fee_min}`, openEnded: true };
  }
  return { text: "—", openEnded: false };
}

function marginText(r: ResearchResult): string | null {
  if (r.profit_margin_min && r.profit_margin_max) {
    return r.profit_margin_min === r.profit_margin_max
      ? `${r.profit_margin_min}% margin`
      : `${r.profit_margin_min}–${r.profit_margin_max}% margin`;
  }
  if (!r.profit_margin_min && r.profit_margin_max) {
    return `up to ${r.profit_margin_max}% margin`;
  }
  return null;
}

function amountText(c: FeeBreakdownItem): string {
  if (c.value_kind === "NOT_VERIFIABLE") return "not disclosed";
  if (c.amount_min && c.amount_max && c.amount_min !== c.amount_max) {
    return `₹${c.amount_min}–₹${c.amount_max}`;
  }
  if (c.amount_min && !c.amount_max) return `≥ ₹${c.amount_min}`;
  return c.amount_min ? `₹${c.amount_min}` : "—";
}

export function ResultCard({ result, winner }: { result: ResearchResult; winner: boolean }) {
  const [open, setOpen] = useState(false);
  const r = result;
  const rangeNote =
    !r.net_profit_min && r.net_profit_max
      ? "best-case profit only — worst case not bounded from public data"
      : r.net_profit_min && r.net_profit_max && r.net_profit_min !== r.net_profit_max
        ? "range (some fees are published as ranges)"
        : null;
  // Loss warning: only when a worst-case (minimum) profit exists AND is negative.
  const minProfit = r.net_profit_min != null ? Number.parseFloat(r.net_profit_min) : null;
  const lossUpTo = minProfit != null && minProfit < 0 ? r.net_profit_min!.replace(/^-/, "") : null;
  const feeDisplay = totalFeeText(r);
  const marginDisplay = marginText(r);

  return (
    <article className={"card-surface overflow-hidden " + (winner ? "ring-2 ring-accent" : "")}>
      <div className="flex items-start justify-between gap-4 p-5">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="font-display text-xl font-semibold">{r.marketplace}</h3>
            {winner && (
              <span className="inline-flex items-center gap-1 rounded-full bg-accent px-2 py-0.5 text-[11px] font-semibold text-accent-foreground">
                <Crown className="size-3" aria-hidden /> Recommended
              </span>
            )}
            <span
              className={
                "rounded-full px-2 py-0.5 text-[11px] font-semibold " +
                (STATUS_STYLE[r.status] ?? "")
              }
            >
              {label(r.status)}
            </span>
            {!r.ranking_eligible && (
              <span className="rounded-full bg-muted px-2 py-0.5 text-[11px] text-muted-foreground">
                Not eligible for definitive ranking
              </span>
            )}
          </div>
          <p className="mt-1 text-xs text-muted-foreground">
            Net profit: <span className="font-medium text-foreground">{profitText(r)}</span>
            {rangeNote ? ` · ${rangeNote}` : ""}
          </p>
        </div>
        <div className="shrink-0 text-right">
          <p className="text-xs text-muted-foreground">Total fees</p>
          <p className="font-display text-lg font-bold tabular-nums">{feeDisplay.text}</p>
          {feeDisplay.openEnded && (
            <p className="text-[11px] text-amber-600 dark:text-amber-400">lower bound only</p>
          )}
          {marginDisplay && (
            <p className="text-xs text-muted-foreground tabular-nums">{marginDisplay}</p>
          )}
        </div>
      </div>

      {lossUpTo && (
        <div
          role="alert"
          className="border-t border-destructive/30 bg-destructive/10 px-5 py-2.5 text-xs font-medium text-destructive"
        >
          ⚠️ Risk warning: under the modeled fee range, this marketplace can result in a loss of up
          to ₹{lossUpTo} per unit.
        </div>
      )}

      {/* Data Source & Assumptions — always visible, concise */}
      <div className="border-t border-border px-5 py-3 text-xs">
        <div className="flex flex-wrap gap-x-4 gap-y-1">
          {r.verified_components.length > 0 && (
            <span className="inline-flex items-center gap-1 text-positive">
              <ShieldCheck className="size-3.5" aria-hidden /> Verified:{" "}
              {r.verified_components.map(label).join(", ")}
            </span>
          )}
          {r.partial_components.length > 0 && (
            <span className="inline-flex items-center gap-1 text-amber-600 dark:text-amber-400">
              <ShieldQuestion className="size-3.5" aria-hidden /> Partial:{" "}
              {r.partial_components.map(label).join(", ")}
            </span>
          )}
          {(r.unavailable_components.length > 0 || r.missing_components.length > 0) && (
            <span className="inline-flex items-center gap-1 text-negative">
              <ShieldAlert className="size-3.5" aria-hidden /> Unavailable:{" "}
              {[...r.unavailable_components, ...r.missing_components].map(label).join(", ")}
            </span>
          )}
        </div>
        {r.limitations.length > 0 && (
          <ul className="mt-2 list-disc space-y-0.5 pl-4 text-muted-foreground">
            {r.limitations.map((l, i) => (
              <li key={i}>{l}</li>
            ))}
          </ul>
        )}
      </div>

      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        aria-expanded={open}
        className="flex w-full items-center justify-between border-t border-border px-5 py-3 text-sm font-medium hover:bg-muted"
      >
        Fee breakdown & sources
        <ChevronDown className={"size-4 transition-transform " + (open ? "rotate-180" : "")} />
      </button>

      {open && (
        <div className="border-t border-border">
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <caption className="sr-only">{r.marketplace} itemized fee breakdown</caption>
              <tbody>
                {r.fee_breakdown.map((c, idx) => (
                  <tr
                    key={`${c.component}-${idx}`}
                    className="border-b border-border/60 align-top last:border-0"
                  >
                    <th
                      scope="row"
                      className="px-5 py-2.5 text-left font-normal text-muted-foreground"
                    >
                      <span className="font-medium text-foreground">{label(c.component)}</span>
                      {c.source_url && (
                        <a
                          href={c.source_url}
                          target="_blank"
                          rel="noreferrer"
                          className="ml-2 text-[11px] underline opacity-75 hover:opacity-100"
                        >
                          source
                        </a>
                      )}
                      {c.notes && (
                        <p className="mt-0.5 text-[11px] leading-snug text-muted-foreground">
                          {c.notes}
                        </p>
                      )}
                    </th>
                    <td className="whitespace-nowrap px-3 py-2.5 tabular-nums">{amountText(c)}</td>
                    <td className="whitespace-nowrap px-5 py-2.5 text-right">
                      <span
                        className={
                          "rounded-full px-2 py-0.5 text-[10px] font-medium " +
                          (CONF_STYLE[c.verification_status] ?? "bg-muted")
                        }
                      >
                        {label(c.verification_status)}
                      </span>
                      {c.last_verified && (
                        <p className="mt-0.5 text-[10px] text-muted-foreground">
                          {c.last_verified}
                        </p>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {r.assumptions.length > 0 && (
            <div className="border-t border-border/60 px-5 py-3 text-xs text-muted-foreground">
              <span className="font-medium text-foreground">Assumptions:</span>{" "}
              {r.assumptions.join(" ")}
            </div>
          )}
        </div>
      )}
    </article>
  );
}
