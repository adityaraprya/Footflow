"use client";

import { useCallback, useEffect, useState } from "react";

type OrderItem = { id: string; description: string; quantity_pairs: number };
type Order = { id: string; order_number: string; status: string; items: OrderItem[] };
type Assumptions = { currency: string; labour_rate_per_hour: number; overhead_per_pair: number };
type CostItem = { order_item_id: string; description: string; quantity_pairs: number; selling_price_per_pair: number | null; revenue: number; estimated_total_cost: number; estimated_cost_per_pair: number; actual_known_cost: number; actual_known_cost_per_pair: number; gross_profit_on_known_cost: number | null };
type Report = { order_id: string; order_number: string; currency: string; total_pairs: number; revenue: number | null; estimated_total_cost: number; actual_known_cost: number; material_cost_complete: boolean; unpriced_material_issue_quantity: number; unissued_required_material_quantity: number; gross_profit_on_known_cost: number | null; gross_margin_percent_on_known_cost: number | null; missing_selling_price_items: number; items: CostItem[] };
type Profit = { order_id: string; order_number: string; status: string; currency: string; pairs: number; revenue: number | null; estimated_cost: number; actual_known_cost: number; material_cost_complete: boolean; gross_profit: number | null; gross_margin_percent: number | null };
const API = process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000";
const field = "mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm";
const money = (value: number | null, currency: string) => value === null ? "Not set" : new Intl.NumberFormat("en-IN", { style: "currency", currency, maximumFractionDigits: 2 }).format(value);

export default function CostingPanel({ token, role }: { token: string; role: string }) {
  const [orders, setOrders] = useState<Order[]>([]);
  const [assumptions, setAssumptions] = useState<Assumptions>({ currency: "INR", labour_rate_per_hour: 0, overhead_per_pair: 0 });
  const [profitability, setProfitability] = useState<Profit[]>([]);
  const [report, setReport] = useState<Report | null>(null);
  const [orderId, setOrderId] = useState("");
  const [itemId, setItemId] = useState("");
  const [price, setPrice] = useState("");
  const [costType, setCostType] = useState("direct_labor");
  const [description, setDescription] = useState("");
  const [minutes, setMinutes] = useState("");
  const [hourlyRate, setHourlyRate] = useState("");
  const [amount, setAmount] = useState("");
  const [costItemId, setCostItemId] = useState("");
  const [labourRate, setLabourRate] = useState("0");
  const [overheadPerPair, setOverheadPerPair] = useState("0");
  const [currency, setCurrency] = useState("INR");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const call = useCallback(async (path: string, method = "GET", body?: unknown) => {
    const response = await fetch(`${API}/api/v1${path}`, {
      method, headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
      ...(body === undefined ? {} : { body: JSON.stringify(body) }),
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(data.detail || `Request failed (${response.status})`);
    return data;
  }, [token]);

  const loadReport = useCallback(async (id: string) => {
    if (!id) { setReport(null); return; }
    setReport(await call(`/costing/orders/${id}/report`));
  }, [call]);

  const refresh = useCallback(async () => {
    const [o, a, p] = await Promise.all([call("/orders"), call("/costing/assumptions"), call("/costing/profitability")]);
    setOrders(o); setAssumptions(a); setProfitability(p);
    setCurrency(a.currency); setLabourRate(String(a.labour_rate_per_hour)); setOverheadPerPair(String(a.overhead_per_pair));
    const selected = orderId || o[0]?.id || "";
    if (selected) { setOrderId(selected); await loadReport(selected); }
  }, [call, loadReport, orderId]);

  useEffect(() => { refresh().catch(e => setError(e.message)); }, [refresh]);

  async function run(action: () => Promise<void>) {
    setBusy(true); setError(""); setNotice("");
    try { await action(); } catch (e) { setError(e instanceof Error ? e.message : "Request failed"); }
    finally { setBusy(false); }
  }

  const selectedOrder = orders.find(o => o.id === orderId);
  const selectedItem = selectedOrder?.items.find(i => i.id === itemId);
  const selectedCostItem = selectedOrder?.items.find(i => i.id === costItemId);

  return <section className="space-y-5">
    <div><h2 className="text-xl font-semibold">Manufacturing costing & profitability</h2><p className="mt-1 text-sm text-slate-500">Compare BOM-based estimates with issued-material cost and recorded labour/overhead. Set order item selling prices to calculate gross margin.</p></div>
    {error && <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>}
    {notice && <p role="status" className="rounded-lg bg-emerald-50 p-3 text-sm text-emerald-700">{notice}</p>}

    <div className="rounded-xl border border-slate-200 bg-white p-5">
      <div className="flex flex-wrap items-center justify-between gap-3"><div><h3 className="font-semibold">Factory costing assumptions</h3><p className="text-xs text-slate-500">Used for estimated labour and overhead. Existing manual labour entries retain their captured rate.</p></div><span className="text-xs text-slate-500">Currency: {assumptions.currency}</span></div>
      <div className="mt-3 grid gap-3 sm:grid-cols-3">
        <label className="text-sm">Currency code<input className={field} maxLength={3} value={currency} onChange={e => setCurrency(e.target.value.toUpperCase())}/></label>
        <label className="text-sm">Labour rate / hour<input className={field} type="number" min="0" step="0.01" value={labourRate} onChange={e => setLabourRate(e.target.value)}/></label>
        <label className="text-sm">Overhead / pair<input className={field} type="number" min="0" step="0.01" value={overheadPerPair} onChange={e => setOverheadPerPair(e.target.value)}/></label>
      </div>
      {role === "admin" && <button disabled={busy || currency.length !== 3} onClick={() => run(async () => { await call("/costing/assumptions", "PUT", { currency, labour_rate_per_hour: Number(labourRate), overhead_per_pair: Number(overheadPerPair) }); await refresh(); setNotice("Factory costing assumptions updated."); })} className="mt-3 rounded-lg bg-slate-900 px-4 py-2 text-sm font-semibold text-white disabled:opacity-40">Save assumptions</button>}
      {role !== "admin" && <p className="mt-2 text-xs text-slate-500">Only administrators can change factory-wide rates.</p>}
    </div>

    <div className="rounded-xl border border-slate-200 bg-white p-5">
      <h3 className="font-semibold">Order cost report</h3>
      <label className="mt-3 block text-sm">Select order<select className={field} value={orderId} onChange={e => { setOrderId(e.target.value); setItemId(""); loadReport(e.target.value).catch(err => setError(err.message)); }}><option value="">Choose order</option>{orders.map(o => <option key={o.id} value={o.id}>{o.order_number} · {o.status}</option>)}</select></label>
      {report && <>
        <div className="mt-4 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
          <div className="rounded-lg bg-slate-50 p-3"><p className="text-xs text-slate-500">Estimated cost</p><p className="mt-1 text-lg font-semibold">{money(report.estimated_total_cost, report.currency)}</p></div>
          <div className="rounded-lg bg-slate-50 p-3"><p className="text-xs text-slate-500">Actual known cost</p><p className="mt-1 text-lg font-semibold">{money(report.actual_known_cost, report.currency)}</p></div>
          <div className="rounded-lg bg-slate-50 p-3"><p className="text-xs text-slate-500">Order revenue</p><p className="mt-1 text-lg font-semibold">{money(report.revenue, report.currency)}</p></div>
          <div className="rounded-lg bg-slate-50 p-3"><p className="text-xs text-slate-500">Gross margin (known cost)</p><p className="mt-1 text-lg font-semibold">{report.gross_margin_percent_on_known_cost === null ? "Not available" : `${report.gross_margin_percent_on_known_cost.toFixed(1)}%`}</p></div>
        </div>
        <div className="mt-3 rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900">
          {report.missing_selling_price_items > 0 && <p>{report.missing_selling_price_items} order item(s) need a selling price before revenue and margin can be calculated.</p>}
          {!report.material_cost_complete && <p>Unpriced issue quantity: {report.unpriced_material_issue_quantity}. Remaining BOM material requirement: {report.unissued_required_material_quantity}. Actual material cost is incomplete.</p>}
          {report.material_cost_complete && report.missing_selling_price_items === 0 && <p>All material issues are costed and all order items have selling prices.</p>}
        </div>
        <div className="mt-4 overflow-x-auto"><table className="w-full min-w-[650px] text-left text-sm"><thead className="border-b text-xs text-slate-500"><tr><th className="py-2">Item</th><th>Pairs</th><th>Est. cost</th><th>Actual known</th><th>Revenue</th><th>Profit*</th></tr></thead><tbody className="divide-y">{report.items.map(item => <tr key={item.order_item_id}><td className="py-3 font-medium">{item.description}</td><td>{item.quantity_pairs}</td><td>{money(item.estimated_total_cost, report.currency)}</td><td>{money(item.actual_known_cost, report.currency)}</td><td>{money(item.revenue, report.currency)}</td><td>{money(item.gross_profit_on_known_cost, report.currency)}</td></tr>)}</tbody></table></div>
        <p className="mt-2 text-xs text-slate-500">* Profit is revenue less recorded/known actual cost; unpriced historical issues may understate cost.</p>
      </>}
    </div>

    {selectedOrder && <div className="grid gap-4 xl:grid-cols-2">
      <article className="rounded-xl border border-slate-200 bg-white p-5">
        <h3 className="font-semibold">Set selling price per pair</h3>
        <p className="mt-1 text-xs text-slate-500">Admin-only price setting for the selected order item.</p>
        <label className="mt-3 block text-sm">Order item<select className={field} value={itemId} onChange={e => setItemId(e.target.value)}><option value="">Choose item</option>{selectedOrder.items.map(i => <option key={i.id} value={i.id}>{i.description} · {i.quantity_pairs} pairs</option>)}</select></label>
        <label className="mt-3 block text-sm">Selling price / pair<input className={field} type="number" min="0" step="0.01" value={price} onChange={e => setPrice(e.target.value)}/></label>
        {role === "admin" && <button disabled={busy || !selectedItem || price === "" || Number(price) < 0} onClick={() => run(async () => { await call(`/costing/orders/${orderId}/items/${itemId}/selling-price`, "PATCH", { selling_price_per_pair: Number(price) }); await loadReport(orderId); await refreshProfitability(); setNotice("Selling price saved."); })} className="mt-3 rounded-lg bg-slate-900 px-4 py-2 text-sm font-semibold text-white disabled:opacity-40">Save selling price</button>}
      </article>

      <article className="rounded-xl border border-slate-200 bg-white p-5">
        <h3 className="font-semibold">Record actual production cost</h3>
        <p className="mt-1 text-xs text-slate-500">Record labour minutes or a direct overhead/other cost. Entries are retained in the order cost ledger.</p>
        <div className="mt-3 grid gap-3 sm:grid-cols-2">
          <label className="text-sm">Cost category<select className={field} value={costType} onChange={e => setCostType(e.target.value)}><option value="direct_labor">Direct labour</option><option value="overhead">Overhead</option><option value="other">Other</option></select></label>
          <label className="text-sm">Allocate to item (optional)<select className={field} value={costItemId} onChange={e => setCostItemId(e.target.value)}><option value="">Whole order</option>{selectedOrder.items.map(i => <option key={i.id} value={i.id}>{i.description}</option>)}</select></label>
          <label className="text-sm sm:col-span-2">Description<input className={field} value={description} onChange={e => setDescription(e.target.value)} placeholder="e.g. stitching labour"/></label>
          {costType === "direct_labor" ? <>
            <label className="text-sm">Labour minutes<input className={field} type="number" min="0.01" step="0.01" value={minutes} onChange={e => setMinutes(e.target.value)}/></label>
            <label className="text-sm">Hourly rate override (optional)<input className={field} type="number" min="0" step="0.01" value={hourlyRate} onChange={e => setHourlyRate(e.target.value)} placeholder={labourRate}/></label>
          </> : <label className="text-sm">Amount<input className={field} type="number" min="0" step="0.01" value={amount} onChange={e => setAmount(e.target.value)}/></label>}
        </div>
        <button disabled={busy || description.trim().length < 2 || (costType === "direct_labor" ? Number(minutes) <= 0 : amount === "" || Number(amount) < 0)} onClick={() => run(async () => {
          await call(`/costing/orders/${orderId}/entries`, "POST", {
            order_item_id: costItemId || null, cost_type: costType, description,
            ...(costType === "direct_labor" ? { labour_minutes: Number(minutes), ...(hourlyRate === "" ? {} : { hourly_rate: Number(hourlyRate) }) } : { amount: Number(amount) }),
          });
          setDescription(""); setMinutes(""); setAmount(""); setHourlyRate(""); await loadReport(orderId); await refreshProfitability(); setNotice("Actual cost entry recorded.");
        })} className="mt-3 rounded-lg bg-slate-900 px-4 py-2 text-sm font-semibold text-white disabled:opacity-40">Record cost entry</button>
      </article>
    </div>}

    <article className="rounded-xl border border-slate-200 bg-white p-5">
      <h3 className="font-semibold">Order profitability register</h3>
      <div className="mt-3 overflow-x-auto"><table className="w-full min-w-[720px] text-left text-sm"><thead className="border-b text-xs text-slate-500"><tr><th className="py-2">Order</th><th>Status</th><th>Pairs</th><th>Revenue</th><th>Estimated cost</th><th>Actual known</th><th>Gross profit*</th></tr></thead><tbody className="divide-y">{profitability.map(p => <tr key={p.order_id}><td className="py-3 font-medium">{p.order_number}</td><td className="capitalize">{p.status.replaceAll("_", " ")}</td><td>{p.pairs}</td><td>{money(p.revenue, p.currency)}</td><td>{money(p.estimated_cost, p.currency)}</td><td>{money(p.actual_known_cost, p.currency)}</td><td>{money(p.gross_profit, p.currency)}{!p.material_cost_complete && <span className="ml-1 text-amber-700">†</span>}</td></tr>)}</tbody></table>{!profitability.length && <p className="py-5 text-center text-sm text-slate-500">No orders available.</p>}</div>
      <p className="mt-2 text-xs text-slate-500">* Gross profit uses known actual costs. † One or more historical material issues have no unit-cost snapshot.</p>
    </article>
  </section>;

  async function refreshProfitability() {
    const rows = await call("/costing/profitability");
    setProfitability(rows);
  }
}
