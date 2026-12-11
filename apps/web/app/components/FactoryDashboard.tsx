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
type Stock = { material_id: string; sku: string; name: string; unit: string; available: number; reorder_level: number; low_stock: boolean };\ntype Capacity = { workstation_count: number; operator_count: number; scheduled_blocks: number; unassigned_blocks: number; workstation_utilization_percent: number | null; operator_utilization_percent: number | null; scheduled_workstation_hours: number; workstation_capacity_hours: number; assigned_operator_hours: number; operator_capacity_hours: number; departments: { department: string; workstation_utilization_percent: number | null; operator_utilization_percent: number | null; unassigned_schedule_blocks: number }[] };
type Props = { token: string; orders: Order[] };

const API = process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000";
const dateLabel = (value?: string | null) => value ? new Date(value).toLocaleDateString() : "Not committed";
const label = (value: string) => value.replaceAll("_", " ");

export default function FactoryDashboard({ token, orders }: Props) {
  const [pairsByOrder, setPairsByOrder] = useState<Record<string, Pair[]>>({});
  const [stock, setStock] = useState<Stock[]>([]);\n  const [capacity, setCapacity] = useState<Capacity | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const activeOrders = orders.filter((order) =>
        ["approved", "in_production", "partially_dispatched"].includes(order.status)
      );
      const [results, stockRows, capacitySnapshot] = await Promise.all([Promise.all(activeOrders.map(async (order) => {
        const response = await fetch(`${API}/api/v1/production/orders/${order.id}/pairs`, {
          headers: { Authorization: `Bearer ${token}` },
        });
        if (!response.ok) {
          const body = await response.json().catch(() => ({}));
          throw new Error(body.detail || `Could not load pairs for ${order.order_number}`);
        }
        return [order.id, await response.json() as Pair[]] as const;
      })), fetch(`${API}/api/v1/inventory/stock`, { headers: { Authorization: `Bearer ${token}` } }).then(async (response) => {
        if (!response.ok) throw new Error("Could not load inventory stock alerts");
        return response.json() as Promise<Stock[]>;
      })]);
      setPairsByOrder(Object.fromEntries(results));
      setStock(stockRows);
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
    { title: "Low-stock materials", value: stock.filter((item) => item.low_stock).length, detail: "Available stock at or below reorder level" },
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
      <article className="rounded-xl border border-slate-200 bg-white p-5">
        <div className="flex flex-wrap items-center justify-between gap-2"><div><h3 className="font-semibold">Material reorder alerts</h3><p className="mt-1 text-xs text-slate-500">Materials where available stock is at or below the configured reorder level.</p></div><span className="rounded-full bg-amber-50 px-2.5 py-1 text-xs font-semibold text-amber-800">{stock.filter((item) => item.low_stock).length} alerts</span></div>
        <div className="mt-3 divide-y divide-slate-100">{stock.filter((item) => item.low_stock).map((item) => <div key={item.material_id} className="flex flex-wrap justify-between gap-3 py-2.5 text-sm"><div><p className="font-medium">{item.sku} · {item.name}</p><p className="text-xs text-slate-500">Reorder level: {item.reorder_level} {item.unit}</p></div><p className="font-semibold text-amber-800">{item.available} {item.unit} available</p></div>)}{!stock.some((item) => item.low_stock) && <p className="py-4 text-sm text-slate-500">{loading ? "Loading stock levels…" : "No materials currently meet the low-stock alert condition."}</p>}</div>
      </article>
      <article className="rounded-xl border border-slate-200 bg-white p-5">
        <div className="flex flex-wrap items-center justify-between gap-2"><div><h3 className="font-semibold">Production capacity · next 7 days</h3><p className="mt-1 text-xs text-slate-500">Scheduled hours compared with recurring shift capacity in the factory timezone.</p></div><span className="text-xs text-slate-500">{capacity?.workstation_count ?? "—"} workstations · {capacity?.operator_count ?? "—"} operators</span></div>
        {capacity ? <><div className="mt-4 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
          <div className="rounded-lg bg-slate-50 p-3"><p className="text-xs text-slate-500">Workstation utilization</p><p className="mt-1 text-2xl font-semibold">{capacity.workstation_utilization_percent === null ? "—" : `${capacity.workstation_utilization_percent}%`}</p><p className="text-xs text-slate-400">{capacity.scheduled_workstation_hours} / {capacity.workstation_capacity_hours} hours</p></div>
          <div className="rounded-lg bg-slate-50 p-3"><p className="text-xs text-slate-500">Assigned operator utilization</p><p className="mt-1 text-2xl font-semibold">{capacity.operator_utilization_percent === null ? "—" : `${capacity.operator_utilization_percent}%`}</p><p className="text-xs text-slate-400">{capacity.assigned_operator_hours} / {capacity.operator_capacity_hours} hours</p></div>
          <div className="rounded-lg bg-slate-50 p-3"><p className="text-xs text-slate-500">Scheduled blocks</p><p className="mt-1 text-2xl font-semibold">{capacity.scheduled_blocks}</p></div>
          <div className="rounded-lg bg-slate-50 p-3"><p className="text-xs text-slate-500">Unassigned blocks</p><p className="mt-1 text-2xl font-semibold">{capacity.unassigned_blocks}</p></div>
        </div><div className="mt-4 grid gap-2 md:grid-cols-2">{capacity.departments.map((item) => <div key={item.department} className="flex flex-wrap justify-between gap-2 rounded-lg border border-slate-100 p-3 text-sm"><span className="font-medium capitalize">{item.department}</span><span className="text-slate-500">Workstations {item.workstation_utilization_percent === null ? "—" : `${item.workstation_utilization_percent}%`} · Operators {item.operator_utilization_percent === null ? "—" : `${item.operator_utilization_percent}%`} · Unassigned {item.unassigned_schedule_blocks}</span></div>)}</div></> : <p className="mt-3 text-sm text-slate-500">Capacity data is not available yet.</p>}
      </article>
      <div className="rounded-xl border border-slate-200 bg-slate-50 px-4 py-3 text-xs leading-5 text-slate-500">
        Coverage note: capacity percentages compare scheduled blocks with configured recurring shifts and active resources; they are planning indicators, not measured machine runtime or attendance.
        <span className="ml-1">All orders: {orders.length} · All ordered pairs: {totalPairs}.</span>
      </div>
    </section>
  );
}
