"use client";

import { useCallback, useEffect, useMemo, useState } from "react";

type OrderItem = { quantity_pairs: number };
type Order = {
  id: string;
  order_number: string;
  status: string;
  committed_delivery_date?: string | null;
  items: OrderItem[];
};
type Pair = { id: string; pair_code: string; size: string; status: string };
type Props = { token: string; orders: Order[] };

const API = process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000";
const dateLabel = (value?: string | null) => value ? new Date(value).toLocaleDateString() : "Not committed";
const label = (value: string) => value.replaceAll("_", " ");

export default function FactoryDashboard({ token, orders }: Props) {
  const [pairsByOrder, setPairsByOrder] = useState<Record<string, Pair[]>>({});
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const activeOrders = orders.filter((order) =>
        ["approved", "in_production", "partially_dispatched"].includes(order.status)
      );
      const results = await Promise.all(activeOrders.map(async (order) => {
        const response = await fetch(`${API}/api/v1/production/orders/${order.id}/pairs`, {
          headers: { Authorization: `Bearer ${token}` },
        });
        if (!response.ok) {
          const body = await response.json().catch(() => ({}));
          throw new Error(body.detail || `Could not load pairs for ${order.order_number}`);
        }
        return [order.id, await response.json() as Pair[]] as const;
      }));
      setPairsByOrder(Object.fromEntries(results));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load factory metrics");
    } finally {
      setLoading(false);
    }
  }, [orders, token]);

  useEffect(() => { void load(); }, [load]);

  const activeOrders = orders.filter((order) =>
    ["approved", "in_production", "partially_dispatched"].includes(order.status)
  );
  const pairs = Object.values(pairsByOrder).flat();
  const stageCounts = useMemo(() => pairs.reduce<Record<string, number>>((counts, pair) => {
    counts[pair.status] = (counts[pair.status] || 0) + 1;
    return counts;
  }, {}), [pairs]);
  const awaitingReview = orders.filter((order) => ["submitted", "under_review"].includes(order.status));
  const overdue = activeOrders.filter((order) =>
    order.committed_delivery_date &&
    new Date(order.committed_delivery_date).getTime() < new Date().setHours(0, 0, 0, 0)
  );
  const totalPairs = orders.reduce((sum, order) =>
    sum + order.items.reduce((count, item) => count + item.quantity_pairs, 0), 0
  );
  const cards = [
    { title: "Awaiting approval", value: awaitingReview.length, detail: "Orders requiring factory review" },
    { title: "Active orders", value: activeOrders.length, detail: "Approved or currently in production" },
    { title: "Tracked pairs", value: pairs.length, detail: "Pair records loaded from production" },
    { title: "Past committed date", value: overdue.length, detail: "Active orders past their committed date" },
  ];

  return (
    <section className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div><p className="text-xs font-semibold uppercase tracking-[0.14em] text-slate-500">Factory control tower</p><h2 className="mt-1 text-xl font-semibold">Today&apos;s operations</h2><p className="mt-1 text-sm text-slate-500">Operational indicators from current orders and individual pair records.</p></div>
        <button onClick={() => void load()} disabled={loading} className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-medium disabled:opacity-50">{loading ? "Refreshing…" : "Refresh factory data"}</button>
      </div>
      {error && <p role="alert" className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">{error}</p>}
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        {cards.map((card) => <article key={card.title} className="rounded-xl border border-slate-200 bg-white p-5"><p className="text-sm text-slate-500">{card.title}</p><p className="mt-2 text-3xl font-semibold tabular-nums">{card.value}</p><p className="mt-2 text-xs text-slate-400">{card.detail}</p></article>)}
      </div>
      <div className="grid gap-5 xl:grid-cols-2">
        <article className="rounded-xl border border-slate-200 bg-white p-5">
          <h3 className="font-semibold">Production status distribution</h3>
          <p className="mt-1 text-xs text-slate-500">Based on generated pair records; statuses are reported as stored by the API.</p>
          {pairs.length ? <div className="mt-4 space-y-3">{Object.entries(stageCounts).sort((a, b) => b[1] - a[1]).map(([status, count]) => <div key={status}><div className="mb-1 flex justify-between text-sm"><span className="capitalize">{label(status)}</span><span className="font-medium tabular-nums">{count}</span></div><div className="h-2 overflow-hidden rounded-full bg-slate-100"><div className="h-full rounded-full bg-slate-800" style={{ width: `${Math.max(3, count / pairs.length * 100)}%` }} /></div></div>)}</div> : <p className="mt-5 rounded-lg bg-slate-50 p-4 text-sm text-slate-500">{loading ? "Loading pair-level production data…" : "No pair records are available for active orders yet."}</p>}
        </article>
        <article className="rounded-xl border border-slate-200 bg-white p-5">
          <h3 className="font-semibold">Priority order queue</h3>
          <p className="mt-1 text-xs text-slate-500">Review required and active manufacturing orders.</p>
          <div className="mt-3 divide-y divide-slate-100">
            {[...awaitingReview, ...activeOrders].slice(0, 8).map((order) => <div key={order.id} className="flex flex-wrap items-center justify-between gap-3 py-3"><div><p className="text-sm font-semibold">{order.order_number}</p><p className="mt-1 text-xs capitalize text-slate-500">{label(order.status)} · {order.items.reduce((sum, item) => sum + item.quantity_pairs, 0)} pairs</p></div><div className="text-right"><p className={`text-xs ${overdue.some((item) => item.id === order.id) ? "font-semibold text-red-700" : "text-slate-500"}`}>{dateLabel(order.committed_delivery_date)}</p><p className="text-[11px] text-slate-400">Committed date</p></div></div>)}
            {!awaitingReview.length && !activeOrders.length && <p className="py-6 text-sm text-slate-500">No priority orders currently require attention.</p>}
          </div>
        </article>
      </div>
      <div className="rounded-xl border border-slate-200 bg-slate-50 px-4 py-3 text-xs leading-5 text-slate-500">
        Coverage note: material shortage alerts, workstation/operator utilization, and live shift capacity are not yet included. This dashboard does not infer those metrics from unavailable data.
        <span className="ml-1">All orders: {orders.length} · All ordered pairs: {totalPairs}.</span>
      </div>
    </section>
  );
}
