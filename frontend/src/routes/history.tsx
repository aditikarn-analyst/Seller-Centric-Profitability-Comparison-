import { createFileRoute, Link } from "@tanstack/react-router";
import { Fragment, useEffect, useState } from "react";
import { ChevronDown, ChevronLeft, ChevronRight, Loader2 } from "lucide-react";
import {
  api,
  apiErrorMessage,
  type ResearchComparisonHistoryItem,
  type ResearchHistoryResponse,
  type ResearchResult,
} from "@/lib/api";
import { useAuth } from "@/context/AuthContext";

const PAGE_SIZE = 20;

const dateFormatter = new Intl.DateTimeFormat(undefined, {
  dateStyle: "medium",
  timeStyle: "short",
});

function formatTimestamp(iso: string): string {
  const parsed = new Date(iso);
  return Number.isNaN(parsed.getTime()) ? iso : dateFormatter.format(parsed);
}

function summarizeProfit(r: ResearchResult): string {
  if (r.net_profit_min && r.net_profit_max) {
    return r.net_profit_min === r.net_profit_max
      ? `₹${r.net_profit_min}`
      : `₹${r.net_profit_min} – ₹${r.net_profit_max}`;
  }
  if (!r.net_profit_min && r.net_profit_max) {
    return `up to ₹${r.net_profit_max}`;
  }
  return "Unavailable";
}

export const Route = createFileRoute("/history")({
  head: () => ({
    meta: [
      { title: "Comparison history — Marketplace Profitability Analyzer" },
      {
        name: "description",
        content: "Review your saved source-verified marketplace profit comparisons, newest first.",
      },
      { property: "og:title", content: "Comparison history — Marketplace Profitability Analyzer" },
      {
        property: "og:description",
        content: "Your saved Amazon, Flipkart, and Meesho profit comparisons.",
      },
    ],
  }),
  component: HistoryPage,
});

function HistoryPage() {
  const { user, loading: authLoading } = useAuth();
  const [history, setHistory] = useState<ResearchHistoryResponse | null>(null);
  const [offset, setOffset] = useState(0);
  const [expandedId, setExpandedId] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!user) return;
    let active = true;
    setLoading(true);
    setError(null);
    api
      .get<ResearchHistoryResponse>("/comparisons/research", {
        params: { limit: PAGE_SIZE, offset },
      })
      .then((res) => {
        if (active) setHistory(res.data);
      })
      .catch((err) => {
        if (active) setError(apiErrorMessage(err, "Could not load your history."));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [user, offset]);

  if (authLoading) {
    return (
      <div className="mx-auto max-w-6xl px-4 py-14 text-sm text-muted-foreground">Loading…</div>
    );
  }

  if (!user) {
    return (
      <div className="mx-auto max-w-md px-4 py-16 text-center">
        <h1 className="font-display text-2xl font-bold">Your comparison history</h1>
        <p className="mt-2 text-sm text-muted-foreground">
          Log in to save and revisit your marketplace profit comparisons.
        </p>
        <div className="mt-6 flex justify-center gap-3">
          <Link
            to="/login"
            className="rounded-md bg-primary px-4 py-2 text-sm font-semibold text-primary-foreground hover:opacity-90"
          >
            Log in
          </Link>
          <Link
            to="/register"
            className="rounded-md border border-border px-4 py-2 text-sm font-medium hover:bg-muted"
          >
            Register
          </Link>
        </div>
      </div>
    );
  }

  const items: ResearchComparisonHistoryItem[] = history?.items ?? [];
  const total = history?.total ?? 0;
  const hasPrev = offset > 0;
  const hasNext = offset + PAGE_SIZE < total;

  return (
    <div className="mx-auto max-w-6xl px-4 py-8">
      <div className="flex flex-wrap items-end justify-between gap-2">
        <div>
          <h1 className="font-display text-3xl font-bold">Comparison history</h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Saved source-verified comparisons for your account, newest first.
          </p>
        </div>
        {total > 0 && (
          <p className="text-xs text-muted-foreground">
            Showing {offset + 1}–{Math.min(offset + items.length, total)} of {total}
          </p>
        )}
      </div>

      {error && (
        <p
          role="alert"
          className="mt-6 rounded-md border border-destructive/40 bg-destructive/10 p-3 text-sm text-destructive"
        >
          {error}
        </p>
      )}

      {loading && (
        <div className="card-surface mt-6 flex items-center gap-3 p-8 text-sm text-muted-foreground">
          <Loader2 className="size-4 animate-spin" aria-hidden /> Loading history…
        </div>
      )}

      {!loading && history && items.length === 0 && (
        <div className="card-surface mt-6 p-8 text-sm text-muted-foreground">
          No saved comparisons yet. Run one on the{" "}
          <Link to="/" className="font-medium text-foreground underline">
            Compare page
          </Link>
          .
        </div>
      )}

      {!loading && items.length > 0 && (
        <div
          tabIndex={0}
          role="region"
          aria-labelledby="history-table-caption"
          className="card-surface mt-6 overflow-x-auto focus:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        >
          <table className="w-full min-w-[740px] text-sm">
            <caption id="history-table-caption" className="sr-only">
              Saved source-verified marketplace profitability comparisons
            </caption>
            <thead>
              <tr className="border-b border-border text-left text-xs uppercase tracking-wide text-muted-foreground">
                <th scope="col" className="px-4 py-3 font-medium">
                  Product
                </th>
                <th scope="col" className="px-4 py-3 font-medium">
                  Category
                </th>
                <th scope="col" className="px-4 py-3 text-right font-medium">
                  Cost / Selling
                </th>
                <th scope="col" className="px-4 py-3 font-medium">
                  Recommended
                </th>
                <th scope="col" className="px-4 py-3 font-medium">
                  Computed
                </th>
                <th scope="col" className="px-4 py-3 text-right font-medium">
                  Details
                </th>
              </tr>
            </thead>
            <tbody>
              {items.map((row) => {
                const isOpen = expandedId === row.research_comparison_id;
                return (
                  <Fragment key={row.research_comparison_id}>
                    <tr className="border-b border-border/60 last:border-0">
                      <th scope="row" className="px-4 py-3 text-left font-medium text-foreground">
                        {row.product_name}
                        <span className="ml-2 rounded bg-muted px-1.5 py-0.5 text-[10px] font-normal text-muted-foreground">
                          v{row.dataset_version}
                        </span>
                      </th>
                      <td className="px-4 py-3 text-muted-foreground">{row.category}</td>
                      <td className="whitespace-nowrap px-4 py-3 text-right tabular-nums">
                        ₹{row.cost_price} / ₹{row.selling_price}
                      </td>
                      <td className="px-4 py-3">
                        {row.definitive_winner ? (
                          <span className="rounded-full bg-positive/15 px-2.5 py-0.5 text-xs font-semibold text-positive">
                            {row.definitive_winner}
                          </span>
                        ) : (
                          <span className="rounded-full bg-muted px-2.5 py-0.5 text-xs text-muted-foreground">
                            No definitive winner
                          </span>
                        )}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 text-muted-foreground">
                        {formatTimestamp(row.computed_at)}
                      </td>
                      <td className="px-4 py-3 text-right">
                        <button
                          type="button"
                          aria-expanded={isOpen}
                          onClick={() => setExpandedId(isOpen ? null : row.research_comparison_id)}
                          className="inline-flex items-center gap-1 rounded-md border border-border px-2.5 py-1 text-xs font-medium hover:bg-muted"
                        >
                          {isOpen ? "Hide" : "View"}
                          <ChevronDown
                            className={
                              "size-3.5 transition-transform " + (isOpen ? "rotate-180" : "")
                            }
                            aria-hidden
                          />
                        </button>
                      </td>
                    </tr>
                    {isOpen && (
                      <tr className="border-b border-border/60 bg-muted/30">
                        <td colSpan={6} className="px-5 py-4">
                          <p className="text-xs text-muted-foreground">{row.recommendation_note}</p>
                          <div className="mt-3 grid gap-3 sm:grid-cols-3">
                            {row.results.map((r) => (
                              <div
                                key={r.marketplace}
                                className="rounded-lg border border-border bg-card p-3 text-xs"
                              >
                                <div className="flex items-center justify-between gap-2">
                                  <span className="font-semibold text-foreground">
                                    {r.marketplace}
                                  </span>
                                  <span className="rounded-full bg-muted px-2 py-0.5 text-[10px] font-medium">
                                    {r.status}
                                  </span>
                                </div>
                                <p className="mt-1.5 tabular-nums text-muted-foreground">
                                  Profit:{" "}
                                  <span className="font-medium text-foreground">
                                    {summarizeProfit(r)}
                                  </span>
                                </p>
                                <p className="mt-0.5 tabular-nums text-muted-foreground">
                                  Fees:{" "}
                                  {r.total_fee_min && r.total_fee_max
                                    ? r.total_fee_min === r.total_fee_max
                                      ? `₹${r.total_fee_min}`
                                      : `₹${r.total_fee_min}–₹${r.total_fee_max}`
                                    : r.total_fee_min
                                      ? `≥ ₹${r.total_fee_min}`
                                      : "—"}
                                </p>
                              </div>
                            ))}
                          </div>
                        </td>
                      </tr>
                    )}
                  </Fragment>
                );
              })}
            </tbody>
          </table>
        </div>
      )}

      {!loading && (hasPrev || hasNext) && (
        <div className="mt-4 flex items-center justify-end gap-2">
          <button
            type="button"
            disabled={!hasPrev}
            onClick={() => setOffset((o) => Math.max(0, o - PAGE_SIZE))}
            className="inline-flex items-center gap-1 rounded-md border border-border px-3 py-1.5 text-sm font-medium hover:bg-muted disabled:opacity-50"
          >
            <ChevronLeft className="size-4" aria-hidden /> Previous
          </button>
          <button
            type="button"
            disabled={!hasNext}
            onClick={() => setOffset((o) => o + PAGE_SIZE)}
            className="inline-flex items-center gap-1 rounded-md border border-border px-3 py-1.5 text-sm font-medium hover:bg-muted disabled:opacity-50"
          >
            Next <ChevronRight className="size-4" aria-hidden />
          </button>
        </div>
      )}
    </div>
  );
}
