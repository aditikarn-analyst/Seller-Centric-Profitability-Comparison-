import { useMemo, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { BarChart3, Info } from "lucide-react";
import type { ResearchResponse, ResearchResult } from "@/lib/api";

type BoundMode = "worst" | "best";

interface WaterfallDatum {
  label: string;
  offset: number;
  delta: number;
  displayValue: string;
  rangeNote: string | null;
  kind: "revenue" | "deduction" | "profit_pos" | "profit_neg";
}

const COMP_LABEL: Record<string, string> = {
  COMMISSION: "Commission",
  FIXED_FEE: "Fixed Fee",
  SHIPPING: "Shipping",
  PAYMENT: "Payment",
  GST: "GST (18%)",
};

function buildWaterfallData(
  result: ResearchResult,
  sellingPrice: number,
  costPrice: number,
  mode: BoundMode,
): WaterfallDatum[] {
  const rows: WaterfallDatum[] = [
    {
      label: "Selling Price",
      offset: 0,
      delta: sellingPrice,
      displayValue: `₹${sellingPrice.toFixed(2)}`,
      rangeNote: null,
      kind: "revenue",
    },
  ];

  let running = sellingPrice;

  for (const comp of result.fee_breakdown) {
    const rawStr = mode === "worst" ? comp.amount_max : comp.amount_min;
    if (rawStr == null) continue;
    const amt = Number.parseFloat(rawStr);
    if (!Number.isFinite(amt) || amt === 0) continue;

    const isRange =
      comp.amount_min != null && comp.amount_max != null && comp.amount_min !== comp.amount_max;

    const nextRunning = running - amt;
    rows.push({
      label: COMP_LABEL[comp.component] ?? comp.component,
      offset: Math.min(running, nextRunning),
      delta: amt,
      displayValue: `-₹${rawStr}`,
      rangeNote: isRange ? `Published range: ₹${comp.amount_min}–₹${comp.amount_max}` : null,
      kind: "deduction",
    });
    running = nextRunning;
  }

  // Cost of goods
  const afterCost = running - costPrice;
  rows.push({
    label: "Product Cost",
    offset: Math.min(running, afterCost),
    delta: costPrice,
    displayValue: `-₹${costPrice.toFixed(2)}`,
    rangeNote: null,
    kind: "deduction",
  });

  const finalProfitStr = mode === "worst" ? result.net_profit_min : result.net_profit_max;
  const finalProfit = finalProfitStr != null ? Number.parseFloat(finalProfitStr) : afterCost;
  const profitIsRange =
    result.net_profit_min != null &&
    result.net_profit_max != null &&
    result.net_profit_min !== result.net_profit_max;

  rows.push({
    label: "Net Profit",
    offset: finalProfit >= 0 ? 0 : finalProfit,
    delta: Math.abs(finalProfit),
    displayValue:
      finalProfit >= 0
        ? `₹${finalProfitStr ?? finalProfit.toFixed(2)}`
        : `-₹${Math.abs(finalProfit).toFixed(2)}`,
    rangeNote: profitIsRange
      ? `Profit band: ₹${result.net_profit_min} – ₹${result.net_profit_max}`
      : null,
    kind: finalProfit >= 0 ? "profit_pos" : "profit_neg",
  });

  return rows;
}

const FILL_BY_KIND: Record<WaterfallDatum["kind"], string> = {
  revenue: "var(--color-primary)",
  deduction: "var(--color-negative)",
  profit_pos: "var(--color-positive)",
  profit_neg: "var(--color-destructive)",
};

export function WaterfallChart({ data }: { data: ResearchResponse }) {
  const boundedCandidates = useMemo(
    () =>
      data.results.filter(
        (r) =>
          r.ranking_eligible &&
          r.total_fee_min != null &&
          r.total_fee_max != null &&
          r.net_profit_min != null &&
          r.net_profit_max != null,
      ),
    [data.results],
  );

  const defaultMarketplace =
    boundedCandidates.find((r) => r.marketplace === data.definitive_winner)?.marketplace ??
    boundedCandidates[0]?.marketplace ??
    null;

  const [selectedName, setSelectedName] = useState<string | null>(defaultMarketplace);
  const [mode, setMode] = useState<BoundMode>("worst");

  const activeResult =
    boundedCandidates.find((r) => r.marketplace === selectedName) ?? boundedCandidates[0] ?? null;

  const sellingPrice = Number.parseFloat(data.product.selling_price);
  const costPrice = Number.parseFloat(data.product.cost_price);

  const chartData = useMemo(() => {
    if (!activeResult || !Number.isFinite(sellingPrice) || !Number.isFinite(costPrice)) {
      return [];
    }
    return buildWaterfallData(activeResult, sellingPrice, costPrice, mode);
  }, [activeResult, sellingPrice, costPrice, mode]);

  if (!activeResult) {
    return (
      <section className="card-surface p-5">
        <div className="flex items-start gap-3">
          <span className="grid size-9 shrink-0 place-items-center rounded-lg bg-muted text-muted-foreground">
            <BarChart3 className="size-4" aria-hidden />
          </span>
          <div>
            <h3 className="font-display text-base font-semibold">Revenue-to-profit waterfall</h3>
            <p className="mt-1 text-xs leading-relaxed text-muted-foreground">
              A bounded waterfall chart cannot be rendered for this SKU because no marketplace has
              fully upper-bounded, publicly verifiable fees for these inputs.
            </p>
          </div>
        </div>
      </section>
    );
  }

  const isRangeResult = activeResult.net_profit_min !== activeResult.net_profit_max;

  return (
    <section className="card-surface p-5" aria-label="Revenue to profit waterfall chart">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h3 className="font-display text-base font-semibold">
            Revenue-to-profit waterfall — {activeResult.marketplace}
          </h3>
          <p className="mt-0.5 text-xs text-muted-foreground">
            {isRangeResult
              ? mode === "worst"
                ? "Showing conservative worst-case bound (maximum published fees)."
                : "Showing optimistic best-case bound (minimum published fees)."
              : "Exact breakdown from verified fee data."}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {boundedCandidates.length > 1 && (
            <select
              aria-label="Select marketplace for waterfall chart"
              className="rounded-md border border-input bg-background px-2.5 py-1 text-xs font-medium"
              value={activeResult.marketplace}
              onChange={(e) => setSelectedName(e.target.value)}
            >
              {boundedCandidates.map((c) => (
                <option key={c.marketplace} value={c.marketplace}>
                  {c.marketplace}
                </option>
              ))}
            </select>
          )}

          {isRangeResult && (
            <div
              role="group"
              aria-label="Fee bound view"
              className="inline-flex rounded-md border border-border bg-muted/60 p-0.5 text-xs"
            >
              <button
                type="button"
                onClick={() => setMode("worst")}
                aria-pressed={mode === "worst"}
                className={
                  "rounded px-2.5 py-1 font-medium transition-colors " +
                  (mode === "worst"
                    ? "bg-card text-foreground shadow-xs"
                    : "text-muted-foreground hover:text-foreground")
                }
              >
                Worst case
              </button>
              <button
                type="button"
                onClick={() => setMode("best")}
                aria-pressed={mode === "best"}
                className={
                  "rounded px-2.5 py-1 font-medium transition-colors " +
                  (mode === "best"
                    ? "bg-card text-foreground shadow-xs"
                    : "text-muted-foreground hover:text-foreground")
                }
              >
                Best case
              </button>
            </div>
          )}
        </div>
      </div>

      <div className="mt-4 h-64 w-full">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={chartData} margin={{ top: 10, right: 12, left: 4, bottom: 8 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="var(--color-border)" vertical={false} />
            <XAxis
              dataKey="label"
              tick={{ fontSize: 11, fill: "var(--color-muted-foreground)" }}
              axisLine={{ stroke: "var(--color-border)" }}
              tickLine={false}
            />
            <YAxis
              tickFormatter={(v: number) => `₹${v}`}
              tick={{ fontSize: 11, fill: "var(--color-muted-foreground)" }}
              axisLine={false}
              tickLine={false}
              width={64}
            />
            <ReferenceLine y={0} stroke="var(--color-border)" strokeWidth={1.5} />
            <Tooltip
              cursor={{ fill: "var(--color-muted)", opacity: 0.4 }}
              content={({ active, payload }) => {
                if (!active || !payload?.length) return null;
                const item = payload[0]?.payload as WaterfallDatum | undefined;
                if (!item) return null;
                return (
                  <div className="rounded-lg border border-border bg-popover px-3 py-2 text-xs text-popover-foreground shadow-md">
                    <p className="font-semibold">{item.label}</p>
                    <p className="mt-0.5 tabular-nums font-medium">{item.displayValue}</p>
                    {item.rangeNote && (
                      <p className="mt-1 text-[11px] text-muted-foreground">{item.rangeNote}</p>
                    )}
                  </div>
                );
              }}
            />
            <Bar dataKey="offset" stackId="wf" fill="transparent" isAnimationActive={false} />
            <Bar dataKey="delta" stackId="wf" radius={[4, 4, 4, 4]} isAnimationActive={false}>
              {chartData.map((entry) => (
                <Cell key={entry.label} fill={FILL_BY_KIND[entry.kind]} />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>

      {isRangeResult && (
        <p className="mt-3 flex items-start gap-1.5 text-[11px] text-muted-foreground">
          <Info className="mt-0.5 size-3.5 shrink-0" aria-hidden />
          <span>
            Because some fees are published as ranges, toggle between Worst case (₹
            {activeResult.net_profit_min} profit) and Best case (₹{activeResult.net_profit_max}{" "}
            profit). Ranges are never collapsed to an artificial midpoint.
          </span>
        </p>
      )}
    </section>
  );
}
