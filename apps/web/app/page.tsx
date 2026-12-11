"use client";

import { FormEvent, useCallback, useEffect, useMemo, useState } from "react";
import InventoryPanel from "./components/InventoryPanel";
import PlanningPanel from "./components/PlanningPanel";
import SchedulingPanel from "./components/SchedulingPanel";
import QualityPanel from "./components/QualityPanel";
import ShipmentPanel from "./components/ShipmentPanel";
import ProcurementPanel from "./components/ProcurementPanel";
import CostingPanel from "./components/CostingPanel";
import FactoryDashboard from "./components/FactoryDashboard";
import AuditPanel from "./components/AuditPanel";

type User = { id: string; email: string; full_name: string; role: "admin" | "buyer" | "factory_staff" };
type Product = { id: string; sku: string; name: string; category: string; description?: string | null; is_custom: boolean };
type OrderItem = { id: string; description: string; quantity_pairs: number; size_breakdown: Record<string, number>; colour?: string | null };
type Order = { id: string; order_number: string; buyer_id: string; status: string; requested_delivery_date?: string | null; committed_delivery_date?: string | null; created_at: string; items: OrderItem[] };
type Pair = { id: string; pair_code: string; size: string; status: string; created_at: string };
type PairTimeline = { pair_code: string; size: string; status: string; events: { id: string; stage: string; event_type: string; result?: string | null; occurred_at: string }[] };
type PairTraceability = {
  pair_code: string; size: string; current_status: string; order_number: string; order_item: string;
  events: { id: string; stage: string; event_type: string; result: string | null; notes: string | null; recorded_by: string; occurred_at: string; batch_id: string | null }[];
  quality_inspections: { id: string; outcome: string; inspector_id: string | null; notes: string | null; inspected_at: string }[];
  defects: { id: string; code: string; category: string; description: string; severity: string; status: string; resolution_notes: string | null; resolved_at: string | null }[];
  material_movements: { material_sku: string; material_name: string; movement_type: string; quantity_delta: number; unit: string; reference: string | null; created_at: string }[];
  shipments: { shipment_number: string; carrier: string; tracking_number: string | null; status: string; dispatched_at: string; delivered_at: string | null; tracking_events: { event_code: string; description: string; location: string | null; occurred_at: string }[] }[];
  limitations: string[];
};
const STAGES = ["material_preparation", "cutting", "skiving", "stitching", "lasting", "sole_attaching", "finishing", "quality_control", "packing", "dispatch"];
type Notice = { kind: "success" | "error"; text: string };

const API = process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000";
const moneyDate = (value?: string | null) => value ? new Date(value).toLocaleDateString() : "Not set";

export default function Home() {
  const [token, setToken] = useState("");
  const [user, setUser] = useState<User | null>(null);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [orders, setOrders] = useState<Order[]>([]);
  const [products, setProducts] = useState<Product[]>([]);
  const [tab, setTab] = useState<"overview" | "orders" | "catalogue" | "production" | "inventory" | "planning" | "scheduling" | "quality" | "shipments" | "procurement" | "costing" | "audit">("overview");
  const [productionOrderId, setProductionOrderId] = useState("");
  const [pairs, setPairs] = useState<Pair[]>([]);
  const [selectedPairs, setSelectedPairs] = useState<string[]>([]);
  const [stage, setStage] = useState("cutting");
  const [eventType, setEventType] = useState("stage_update");
  const [pairCodeInput, setPairCodeInput] = useState("");
  const [timeline, setTimeline] = useState<PairTimeline | null>(null);
  const [traceability, setTraceability] = useState<PairTraceability | null>(null);
  const [batchNotes, setBatchNotes] = useState("");
  const [qrImageUrl, setQrImageUrl] = useState("");
  const [loading, setLoading] = useState(false);
  const [notice, setNotice] = useState<Notice | null>(null);
  const [description, setDescription] = useState("");
  const [selectedProductId, setSelectedProductId] = useState("");
  const [quantity, setQuantity] = useState("10");
  const [sizes, setSizes] = useState("6:2,7:3,8:3,9:2");
  const [requestedDate, setRequestedDate] = useState("");

  const request = useCallback(async (path: string, init: RequestInit = {}) => {
    const response = await fetch(`${API}/api/v1${path}`, {
      ...init,
      headers: { "Content-Type": "application/json", ...(token ? { Authorization: `Bearer ${token}` } : {}), ...init.headers },
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(data.detail || `Request failed (${response.status})`);
    return data;
  }, [token]);

  useEffect(() => () => { if (qrImageUrl) URL.revokeObjectURL(qrImageUrl); }, [qrImageUrl]);

  const refresh = useCallback(async () => {
    if (!token) return;
    const [orderData, productData] = await Promise.all([request("/orders"), request("/products")]);
    setOrders(orderData);
    setProducts(productData);
  }, [request, token]);

  useEffect(() => {
    if (!token) return;
    let active = true;
    request("/auth/me").then((profile) => {
      if (active) setUser(profile);
    }).catch(() => {
      if (active) { setToken(""); setUser(null); setNotice({ kind: "error", text: "Your session is invalid. Please sign in again." }); }
    });
    return () => { active = false; };
  }, [request, token]);

  useEffect(() => {
    if (!user) return;
    setLoading(true);
    refresh().catch((error) => setNotice({ kind: "error", text: error.message })).finally(() => setLoading(false));
  }, [user, refresh]);

  const metrics = useMemo(() => ({
    total: orders.length,
    pending: orders.filter((order) => ["submitted", "under_review"].includes(order.status)).length,
    production: orders.filter((order) => ["in_production", "partially_dispatched"].includes(order.status)).length,
    pairs: orders.reduce((sum, order) => sum + order.items.reduce((n, item) => n + item.quantity_pairs, 0), 0),
  }), [orders]);

  async function signIn(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setLoading(true); setNotice(null);
    try {
      const result = await fetch(`${API}/api/v1/auth/login`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ email, password }) });
      const data = await result.json();
      if (!result.ok) throw new Error(data.detail || "Unable to sign in");
      setToken(data.access_token);
      setPassword("");
    } catch (error) { setNotice({ kind: "error", text: error instanceof Error ? error.message : "Sign-in failed" }); }
    finally { setLoading(false); }
  }

  async function submitOrder(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setLoading(true); setNotice(null);
    try {
      const sizeBreakdown = Object.fromEntries(sizes.split(",").map((entry) => {
        const [size, count] = entry.trim().split(":");
        return [size.trim(), Number(count)];
      }));
      if (Object.values(sizeBreakdown).some((count) => !Number.isInteger(count) || count <= 0) ||
          Object.values(sizeBreakdown).reduce((sum, count) => sum + count, 0) !== Number(quantity)) {
        throw new Error("Size quantities must be positive integers and add up to the total pairs.");
      }
      await request("/orders", { method: "POST", body: JSON.stringify({
        requested_delivery_date: requestedDate ? new Date(requestedDate).toISOString() : null,
        items: [{ product_id: selectedProductId, description, quantity_pairs: Number(quantity), size_breakdown: sizeBreakdown }],
      }) });
      setNotice({ kind: "success", text: "Order submitted to the factory for review." });
      setDescription(""); setSelectedProductId(""); await refresh(); setTab("orders");
    } catch (error) { setNotice({ kind: "error", text: error instanceof Error ? error.message : "Could not submit order" }); }
    finally { setLoading(false); }
  }


  async function loadPairs(orderId: string) {
    setProductionOrderId(orderId); setSelectedPairs([]); setTimeline(null); setTraceability(null);
    const result = await request(`/production/orders/${orderId}/pairs`);
    setPairs(result);
  }

  async function generatePairs(order: Order) {
    setLoading(true); setNotice(null);
    try {
      const result = await request(`/production/orders/${order.id}/generate-pairs`, { method: "POST" });
      setPairs(result); setProductionOrderId(order.id); setSelectedPairs([]);
      setNotice({ kind: "success", text: `${result.length} pair records ready for ${order.order_number}.` });
      await refresh();
    } catch (error) { setNotice({ kind: "error", text: error instanceof Error ? error.message : "Pair generation failed" }); }
    finally { setLoading(false); }
  }

  async function lookupPair(code: string) {
    const clean = code.trim().toUpperCase();
    if (!clean) return;
    try {
      const result = await request(`/production/pairs/${encodeURIComponent(clean)}`);
      setTimeline(result); setTraceability(null); setPairCodeInput(clean);
    } catch (error) { setNotice({ kind: "error", text: error instanceof Error ? error.message : "Pair not found" }); setTimeline(null); }
  }


  async function loadTraceability(code: string) {
    try {
      const result = await request(`/production/pairs/${encodeURIComponent(code.trim())}/traceability`);
      setTraceability(result);
    } catch (error) {
      setNotice({ kind: "error", text: error instanceof Error ? error.message : "Traceability record could not be loaded" });
      setTraceability(null);
    }
  }

  async function recordPairEvent() {
    if (!pairCodeInput.trim()) return;
    setLoading(true);
    try {
      await request(`/production/pairs/${encodeURIComponent(pairCodeInput.trim())}/events`, {
        method: "POST", body: JSON.stringify({ stage, event_type: eventType }),
      });
      await lookupPair(pairCodeInput);
      if (productionOrderId) await loadPairs(productionOrderId);
      setNotice({ kind: "success", text: "Production event recorded." });
    } catch (error) { setNotice({ kind: "error", text: error instanceof Error ? error.message : "Could not record event" }); }
    finally { setLoading(false); }
  }

  async function showQr(code: string) {
    try {
      const response = await fetch(`${API}/api/v1/production/qr/${encodeURIComponent(code)}`, { headers: { Authorization: `Bearer ${token}` } });
      if (!response.ok) throw new Error("QR image could not be loaded");
      const url = URL.createObjectURL(await response.blob());
      setQrImageUrl(url);
    } catch (error) { setNotice({ kind: "error", text: error instanceof Error ? error.message : "QR generation failed" }); }
  }

  async function recordBatch() {
    if (!selectedPairs.length) return;
    setLoading(true);
    try {
      const result = await request("/production/batches", { method: "POST", body: JSON.stringify({ stage, event_type: eventType, pair_ids: selectedPairs, notes: batchNotes || null }) });
      setNotice({ kind: "success", text: `Batch ${result.batch_code} recorded for ${result.pair_count} pairs.` });
      setBatchNotes(""); if (productionOrderId) await loadPairs(productionOrderId);
    } catch (error) { setNotice({ kind: "error", text: error instanceof Error ? error.message : "Batch update failed" }); }
    finally { setLoading(false); }
  }

  async function review(order: Order, status: "approved" | "rejected") {
    const date = status === "approved" ? window.prompt("Enter factory committed delivery date (YYYY-MM-DD):") : null;
    if (status === "approved" && !date) return;
    setLoading(true);
    try {
      await request(`/orders/${order.id}/review`, { method: "PATCH", body: JSON.stringify({ status, committed_delivery_date: date ? new Date(date).toISOString() : null }) });
      setNotice({ kind: "success", text: `${order.order_number} ${status}.` }); await refresh();
    } catch (error) { setNotice({ kind: "error", text: error instanceof Error ? error.message : "Review failed" }); }
    finally { setLoading(false); }
  }

  if (!user) return (
    <main className="flex min-h-screen items-center justify-center px-5 py-12">
      <section className="w-full max-w-md rounded-2xl border border-slate-200 bg-white p-8 shadow-sm">
        <div className="mb-8">
          <div className="text-2xl font-black tracking-[0.18em] text-slate-900">FOOTFLOW</div>
          <p className="mt-2 text-sm text-slate-500">Leather footwear operations platform</p>
        </div>
        <h1 className="text-2xl font-semibold">Sign in to your workspace</h1>
        <p className="mt-2 text-sm text-slate-500">Use the account provided by factory management.</p>
        <form onSubmit={signIn} className="mt-7 space-y-4">
          <label className="block text-sm font-medium">Email<input required type="email" value={email} onChange={(e) => setEmail(e.target.value)} className="mt-1.5 w-full rounded-lg border border-slate-300 px-3 py-2.5 outline-none focus:border-slate-900" /></label>
          <label className="block text-sm font-medium">Password<input required type="password" value={password} onChange={(e) => setPassword(e.target.value)} className="mt-1.5 w-full rounded-lg border border-slate-300 px-3 py-2.5 outline-none focus:border-slate-900" /></label>
          <button disabled={loading} className="w-full rounded-lg bg-slate-900 px-4 py-3 text-sm font-semibold text-white disabled:opacity-50">{loading ? "Signing in…" : "Sign in"}</button>
        </form>
        {notice && <p role="alert" className={`mt-4 rounded-lg p-3 text-sm ${notice.kind === "error" ? "bg-red-50 text-red-700" : "bg-emerald-50 text-emerald-700"}`}>{notice.text}</p>}
        <p className="mt-6 text-xs leading-5 text-slate-400">Accounts are created by an administrator. Public self-registration is disabled.</p>
      </section>
    </main>
  );

  return (
    <main className="min-h-screen">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-5 py-4">
          <div><div className="text-xl font-black tracking-[0.16em]">FOOTFLOW</div><div className="text-xs text-slate-500">Manufacturing operations</div></div>
          <div className="flex items-center gap-4"><div className="text-right"><p className="text-sm font-semibold">{user.full_name}</p><p className="text-xs capitalize text-slate-500">{user.role.replace("_", " ")}</p></div><button onClick={() => { setToken(""); setUser(null); setOrders([]); }} className="rounded-lg border border-slate-300 px-3 py-2 text-sm">Sign out</button></div>
        </div>
      </header>
      <div className="mx-auto max-w-7xl space-y-6 px-5 py-8">
        <section className="flex flex-wrap items-end justify-between gap-4">
          <div><p className="text-xs font-semibold tracking-[0.16em] text-slate-500">WORKSPACE / {user.role.toUpperCase()}</p><h1 className="mt-2 text-3xl font-semibold">Good to see you, {user.full_name.split(" ")[0]}.</h1><p className="mt-1 text-sm text-slate-500">Track orders and manufacturing activity from one place.</p></div>
          <button onClick={() => refresh().catch((e) => setNotice({ kind: "error", text: e.message }))} className="rounded-lg border border-slate-300 bg-white px-4 py-2.5 text-sm font-medium">↻ Refresh data</button>
        </section>
        {notice && <div role="status" className={`rounded-lg p-3 text-sm ${notice.kind === "error" ? "bg-red-50 text-red-700" : "bg-emerald-50 text-emerald-700"}`}>{notice.text}</div>}
        <nav className="flex gap-2 border-b border-slate-200">
          {(["overview", "orders", "catalogue", "shipments", ...(user.role !== "buyer" ? ["costing" as const] : []), ...(user.role !== "buyer" ? ["procurement" as const] : []), ...(user.role !== "buyer" ? ["production" as const, "inventory" as const, "planning" as const, "scheduling" as const, "quality" as const, "audit" as const] : [])] as const).map((item) => <button key={item} onClick={() => setTab(item)} className={`border-b-2 px-4 py-3 text-sm font-medium capitalize ${tab === item ? "border-slate-900 text-slate-900" : "border-transparent text-slate-500"}`}>{item}</button>)}
        </nav>
        {tab === "overview" && <>
          {user.role !== "buyer" && <FactoryDashboard token={token} orders={orders} />}
          <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            {[["Orders", metrics.total], ["Awaiting review", metrics.pending], ["In production", metrics.production], ["Pairs ordered", metrics.pairs]].map(([label, value]) => <article key={label} className="rounded-xl border border-slate-200 bg-white p-5"><p className="text-sm text-slate-500">{label}</p><p className="mt-3 text-3xl font-semibold">{value}</p><p className="mt-2 text-xs text-slate-400">Live API records</p></article>)}
          </section>
          <section className="rounded-xl border border-slate-200 bg-white p-6"><div className="flex items-center justify-between"><h2 className="font-semibold">Recent orders</h2><button onClick={() => setTab("orders")} className="text-sm font-medium text-blue-700">View all →</button></div><OrderTable orders={orders.slice(0, 5)} /></section>
          {user.role === "buyer" && <OrderForm products={products} selectedProductId={selectedProductId} setSelectedProductId={setSelectedProductId} description={description} setDescription={setDescription} quantity={quantity} setQuantity={setQuantity} sizes={sizes} setSizes={setSizes} requestedDate={requestedDate} setRequestedDate={setRequestedDate} submitOrder={submitOrder} loading={loading} />}
        </>}
        {tab === "orders" && <section className="rounded-xl border border-slate-200 bg-white p-6"><h2 className="font-semibold">Order management</h2><p className="mt-1 text-sm text-slate-500">Orders visible to your account.</p><OrderTable orders={orders} />
          {user.role === "buyer" && <div className="mt-5 space-y-3"><h3 className="text-sm font-semibold">Pair-level tracking</h3>{orders.filter((order) => ["approved", "in_production", "partially_dispatched", "completed"].includes(order.status)).map((order) => <div key={order.id} className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-200 p-3"><span className="text-sm font-medium">{order.order_number}</span><button onClick={() => loadPairs(order.id).catch((e) => setNotice({ kind: "error", text: e.message }))} className="text-xs font-semibold text-blue-700">View pair codes</button></div>)}
            {pairs.length > 0 && <div className="rounded-lg bg-slate-50 p-3"><p className="mb-2 text-xs text-slate-500">Pairs for selected order</p><div className="flex flex-wrap gap-2">{pairs.map((pair) => <button key={pair.id} onClick={() => lookupPair(pair.pair_code)} className="rounded-md border border-slate-200 bg-white px-3 py-2 text-left"><span className="block font-mono text-xs">{pair.pair_code}</span><span className="text-xs capitalize text-slate-500">Size {pair.size} · {pair.status.replaceAll("_", " ")}</span></button>)}</div></div>}
            {timeline && <div className="rounded-lg bg-slate-50 p-4"><p className="font-mono text-sm font-semibold">{timeline.pair_code} · Size {timeline.size}</p><p className="mt-1 text-xs capitalize text-slate-500">Current status: {timeline.status.replaceAll("_", " ")}</p><div className="mt-3 space-y-2">{timeline.events.map((event) => <div key={event.id} className="flex justify-between gap-3 border-l-2 border-slate-300 py-1 pl-3 text-sm"><span className="capitalize">{event.stage.replaceAll("_", " ")} · {event.event_type.replaceAll("_", " ")}</span><time className="text-xs text-slate-400">{new Date(event.occurred_at).toLocaleDateString()}</time></div>)}</div></div>}
          </div>}
          <div className="mt-4 space-y-2">{user.role !== "buyer" && orders.filter((o) => ["submitted", "under_review"].includes(o.status)).map((order) => <div key={order.id} className="flex flex-wrap items-center justify-between gap-3 rounded-lg bg-slate-50 p-3"><span className="text-sm font-medium">{order.order_number} · {order.items.reduce((n, i) => n + i.quantity_pairs, 0)} pairs</span><div className="flex gap-2"><button onClick={() => review(order, "approved")} disabled={loading} className="rounded-md bg-emerald-700 px-3 py-2 text-xs font-semibold text-white">Approve</button><button onClick={() => review(order, "rejected")} disabled={loading} className="rounded-md border border-red-200 px-3 py-2 text-xs font-semibold text-red-700">Reject</button></div></div>)}</div></section>}

        {tab === "production" && user.role !== "buyer" && <section className="space-y-5">
          <article className="rounded-xl border border-slate-200 bg-white p-6">
            <h2 className="font-semibold">Factory production queue</h2>
            <p className="mt-1 text-sm text-slate-500">Generate pair records for approved orders, then manage pair and batch operations.</p>
            <div className="mt-4 space-y-3">{orders.filter((order) => ["approved", "in_production"].includes(order.status)).map((order) => <div key={order.id} className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-200 p-4"><div><p className="font-semibold">{order.order_number}</p><p className="text-xs text-slate-500">{order.items.reduce((n, item) => n + item.quantity_pairs, 0)} pairs · committed {moneyDate(order.committed_delivery_date)}</p></div><div className="flex gap-2"><button onClick={() => generatePairs(order)} disabled={loading} className="rounded-lg bg-slate-900 px-3 py-2 text-xs font-semibold text-white">Generate / refresh pairs</button><button onClick={() => loadPairs(order.id).catch((e) => setNotice({ kind: "error", text: e.message }))} className="rounded-lg border border-slate-300 px-3 py-2 text-xs font-semibold">Open pairs</button></div></div>)}{orders.filter((order) => ["approved", "in_production"].includes(order.status)).length === 0 && <p className="py-6 text-center text-sm text-slate-500">No approved orders in the production queue.</p>}</div>
          </article>
          <article className="rounded-xl border border-slate-200 bg-white p-6">
            <div className="flex flex-wrap items-center justify-between gap-3"><div><h2 className="font-semibold">Pair workbench</h2><p className="mt-1 text-sm text-slate-500">{productionOrderId ? "Selected order pairs" : "Choose an order above to load pairs."}</p></div><span className="text-xs text-slate-500">{pairs.length} pairs loaded</span></div>
            {pairs.length > 0 && <>
              <div className="mt-4 flex flex-wrap items-center gap-3"><label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={selectedPairs.length === pairs.length && pairs.length > 0} onChange={(e) => setSelectedPairs(e.target.checked ? pairs.map((pair) => pair.id) : [])} /> Select all</label><span className="text-xs text-slate-500">{selectedPairs.length} selected</span></div>
              <div className="mt-3 max-h-80 overflow-auto rounded-lg border border-slate-200"><table className="w-full text-left text-sm"><thead className="sticky top-0 bg-slate-50 text-xs text-slate-500"><tr><th className="p-3">Select</th><th>Pair code</th><th>Size</th><th>Status</th><th>Actions</th></tr></thead><tbody>{pairs.map((pair) => <tr key={pair.id} className="border-t border-slate-100"><td className="p-3"><input type="checkbox" checked={selectedPairs.includes(pair.id)} onChange={(e) => setSelectedPairs((current) => e.target.checked ? [...current, pair.id] : current.filter((id) => id !== pair.id))} /></td><td className="font-mono text-xs">{pair.pair_code}</td><td>{pair.size}</td><td className="capitalize">{pair.status.replaceAll("_", " ")}</td><td><div className="flex gap-3"><button onClick={() => lookupPair(pair.pair_code)} className="text-xs font-semibold text-blue-700">Timeline</button><button onClick={() => showQr(pair.pair_code)} className="text-xs font-semibold text-blue-700">QR</button></div></td></tr>)}</tbody></table></div>
              <div className="mt-5 grid gap-3 md:grid-cols-[1fr_1fr_auto]"><label className="text-sm font-medium">Production stage<select value={stage} onChange={(e) => setStage(e.target.value)} className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2">{STAGES.map((s) => <option key={s} value={s}>{s.replaceAll("_", " ")}</option>)}</select></label><label className="text-sm font-medium">Batch event<select value={eventType} onChange={(e) => setEventType(e.target.value)} className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2">{["stage_update", "quality_hold", "quality_pass", "rework", "packed", "dispatched"].map((e) => <option key={e} value={e}>{e.replaceAll("_", " ")}</option>)}</select></label><label className="text-sm font-medium">Batch note<input value={batchNotes} onChange={(e) => setBatchNotes(e.target.value)} placeholder="Optional batch note" className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2 font-normal" /></label><button onClick={recordBatch} disabled={loading || selectedPairs.length === 0} className="self-end rounded-lg bg-slate-900 px-4 py-2.5 text-sm font-semibold text-white disabled:opacity-40">Record batch</button></div>
            </>}
          </article>
          <article className="rounded-xl border border-slate-200 bg-white p-6">
            <h2 className="font-semibold">QR / pair scan station</h2><p className="mt-1 text-sm text-slate-500">Scan a pair QR code with a USB/Bluetooth scanner, or type the printed pair code.</p>
            <form onSubmit={(e) => { e.preventDefault(); lookupPair(pairCodeInput); }} className="mt-4 flex flex-wrap gap-2"><input autoComplete="off" value={pairCodeInput} onChange={(e) => setPairCodeInput(e.target.value)} placeholder="FFP-XXXXXXXXXXXX" className="min-w-0 flex-1 rounded-lg border border-slate-300 px-3 py-2.5 font-mono text-sm" /><button className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-semibold">Find pair</button></form>
            {qrImageUrl && <div className="mt-4 inline-flex flex-col items-center rounded-lg border border-slate-200 p-3"><img src={qrImageUrl} alt="Pair QR code" className="h-40 w-40" /><button onClick={() => setQrImageUrl("")} className="mt-2 text-xs text-slate-500">Close QR</button></div>}
            {timeline && <div className="mt-5 rounded-lg bg-slate-50 p-4"><div className="flex flex-wrap items-center justify-between gap-2"><div><p className="font-mono font-semibold">{timeline.pair_code}</p><p className="text-xs text-slate-500">Size {timeline.size} · {timeline.status.replaceAll("_", " ")}</p></div><span className="text-xs text-slate-500">{timeline.events.length} events</span></div>
              <div className="mt-4 space-y-2">{timeline.events.map((event) => <div key={event.id} className="flex justify-between gap-3 border-l-2 border-slate-300 py-1 pl-3 text-sm"><span className="capitalize">{event.stage.replaceAll("_", " ")} · {event.event_type.replaceAll("_", " ")}</span><time className="text-xs text-slate-400">{new Date(event.occurred_at).toLocaleString()}</time></div>)}</div>
              <div className="mt-4"><button onClick={() => loadTraceability(timeline.pair_code)} className="rounded-lg border border-slate-300 px-3 py-2 text-xs font-semibold">Load full traceability record</button></div>
              {traceability && <div className="mt-4 space-y-4 rounded-lg border border-slate-200 bg-white p-4">
                <div><p className="font-semibold">Pair traceability · {traceability.pair_code}</p><p className="text-xs text-slate-500">{traceability.order_number} · {traceability.order_item} · Size {traceability.size} · {traceability.current_status.replaceAll("_", " ")}</p></div>
                <div><h4 className="text-sm font-semibold">Production activity and accountability</h4><div className="mt-2 space-y-2">{traceability.events.map((event) => <div key={event.id} className="rounded-md bg-slate-50 p-3 text-xs"><div className="flex flex-wrap justify-between gap-2"><span className="font-semibold">{event.stage.replaceAll("_", " ")} · {event.event_type.replaceAll("_", " ")}</span><time className="text-slate-400">{new Date(event.occurred_at).toLocaleString()}</time></div><p className="mt-1 text-slate-600">Recorded by {event.recorded_by}{event.batch_id ? " · Batch operation" : ""}</p>{event.notes && <p className="mt-1 text-slate-500">{event.notes}</p>}</div>)}{traceability.events.length === 0 && <p className="text-xs text-slate-500">No production events recorded.</p>}</div></div>
                <div className="grid gap-4 md:grid-cols-2">
                  <div><h4 className="text-sm font-semibold">Quality inspections</h4>{traceability.quality_inspections.map((inspection) => <p key={inspection.id} className="mt-2 text-xs text-slate-600">{inspection.outcome.toUpperCase()} · {new Date(inspection.inspected_at).toLocaleString()}{inspection.notes ? ` · ${inspection.notes}` : ""}</p>)}{traceability.quality_inspections.length === 0 && <p className="mt-2 text-xs text-slate-500">No inspections recorded.</p>}</div>
                  <div><h4 className="text-sm font-semibold">Defects and rework</h4>{traceability.defects.map((defect) => <p key={defect.id} className="mt-2 text-xs text-slate-600">{defect.code} · {defect.severity} · {defect.status}{defect.resolution_notes ? ` · ${defect.resolution_notes}` : ""}</p>)}{traceability.defects.length === 0 && <p className="mt-2 text-xs text-slate-500">No defects recorded.</p>}</div>
                  <div><h4 className="text-sm font-semibold">Order-linked material movements</h4>{traceability.material_movements.map((movement, index) => <p key={`${movement.material_sku}-${index}`} className="mt-2 text-xs text-slate-600">{movement.material_name} · {movement.movement_type} · {movement.quantity_delta} {movement.unit}</p>)}{traceability.material_movements.length === 0 && <p className="mt-2 text-xs text-slate-500">No linked material movements.</p>}</div>
                  <div><h4 className="text-sm font-semibold">Dispatch and delivery</h4>{traceability.shipments.map((shipment) => <div key={shipment.shipment_number} className="mt-2 text-xs text-slate-600">{shipment.shipment_number} · {shipment.carrier} · {shipment.status}{shipment.tracking_number ? ` · ${shipment.tracking_number}` : ""}{shipment.tracking_events.map((event, index) => <p key={index} className="mt-1 text-slate-500">{event.event_code} · {event.description} · {new Date(event.occurred_at).toLocaleString()}</p>)}</div>)}{traceability.shipments.length === 0 && <p className="mt-2 text-xs text-slate-500">Not dispatched.</p>}</div>
                </div>
                <div className="rounded-md bg-amber-50 p-3"><p className="text-xs font-semibold text-amber-900">Traceability scope</p>{traceability.limitations.map((limitation, index) => <p key={index} className="mt-1 text-xs text-amber-800">{limitation}</p>)}</div>
              </div>}
              <div className="mt-5 grid gap-3 md:grid-cols-[1fr_1fr_1fr_auto]"><label className="text-sm font-medium">Stage<select value={stage} onChange={(e) => setStage(e.target.value)} className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2">{STAGES.map((s) => <option key={s} value={s}>{s.replaceAll("_", " ")}</option>)}</select></label><label className="text-sm font-medium">Event<select value={eventType} onChange={(e) => setEventType(e.target.value)} className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2">{["stage_update", "quality_hold", "quality_pass", "rework", "packed", "dispatched"].map((e) => <option key={e} value={e}>{e.replaceAll("_", " ")}</option>)}</select></label><button onClick={recordPairEvent} disabled={loading} className="self-end rounded-lg bg-slate-900 px-4 py-2.5 text-sm font-semibold text-white">Record event</button></div>
            </div>}
          </article>
        </section>}
        {tab === "inventory" && user.role !== "buyer" && <InventoryPanel token={token} />}
        {tab === "planning" && user.role !== "buyer" && <PlanningPanel token={token} products={products} orders={orders} />}
        {tab === "scheduling" && user.role !== "buyer" && <SchedulingPanel token={token} orders={orders} />}
        {tab === "quality" && user.role !== "buyer" && <QualityPanel token={token} products={products} orders={orders} />}
        {tab === "shipments" && <ShipmentPanel token={token} orders={orders} role={user.role} />}
        {tab === "procurement" && user.role !== "buyer" && <ProcurementPanel token={token} role={user.role} />}
        {tab === "costing" && user.role !== "buyer" && <CostingPanel token={token} role={user.role} />}
        {tab === "audit" && user.role !== "buyer" && <AuditPanel token={token} role={user.role} />}
        {tab === "catalogue" && <section className="rounded-xl border border-slate-200 bg-white p-6"><h2 className="font-semibold">Product catalogue</h2><p className="mt-1 text-sm text-slate-500">Active factory products available for order planning.</p><div className="mt-5 grid gap-3 md:grid-cols-2">{products.map((product) => <article key={product.id} className="rounded-lg border border-slate-200 p-4"><div className="flex justify-between gap-3"><h3 className="font-semibold">{product.name}</h3><span className="text-xs text-slate-500">{product.sku}</span></div><p className="mt-1 text-sm text-slate-500">{product.category}{product.is_custom ? " · Customizable" : ""}</p>{product.description && <p className="mt-2 text-sm text-slate-600">{product.description}</p>}</article>)}{products.length === 0 && <p className="text-sm text-slate-500">No active products have been added yet.</p>}</div></section>}
        <footer className="pb-6 text-xs text-slate-400">Footflow · Factory operations workspace · Data is loaded from the connected API.</footer>
      </div>
    </main>
  );
}

function OrderTable({ orders }: { orders: Order[] }) {
  if (!orders.length) return <p className="py-8 text-center text-sm text-slate-500">No orders found.</p>;
  return <div className="mt-4 overflow-x-auto"><table className="w-full min-w-[620px] text-left text-sm"><thead className="text-xs uppercase tracking-wide text-slate-400"><tr><th className="py-3">Order</th><th>Items / pairs</th><th>Status</th><th>Requested</th><th>Committed</th></tr></thead><tbody>{orders.map((order) => <tr key={order.id} className="border-t border-slate-100"><td className="py-3 font-semibold">{order.order_number}</td><td>{order.items.length} items · {order.items.reduce((n, i) => n + i.quantity_pairs, 0)} pairs</td><td><span className="rounded-full bg-slate-100 px-2.5 py-1 text-xs capitalize">{order.status.replaceAll("_", " ")}</span></td><td>{moneyDate(order.requested_delivery_date)}</td><td>{moneyDate(order.committed_delivery_date)}</td></tr>)}</tbody></table></div>;
}

function OrderForm({ products, selectedProductId, setSelectedProductId, description, setDescription, quantity, setQuantity, sizes, setSizes, requestedDate, setRequestedDate, submitOrder, loading }: {
  products: Product[]; selectedProductId: string; setSelectedProductId: (v: string) => void; description: string; setDescription: (v: string) => void; quantity: string; setQuantity: (v: string) => void;
  sizes: string; setSizes: (v: string) => void; requestedDate: string; setRequestedDate: (v: string) => void;
  submitOrder: (event: FormEvent<HTMLFormElement>) => void; loading: boolean;
}) {
  return <section className="rounded-xl border border-slate-200 bg-white p-6"><h2 className="font-semibold">Place a new order</h2><p className="mt-1 text-sm text-slate-500">Submit a footwear requirement for factory review.</p><form onSubmit={submitOrder} className="mt-5 grid gap-4 md:grid-cols-2"><label className="text-sm font-medium">Catalogue product<select required value={selectedProductId} onChange={(e) => setSelectedProductId(e.target.value)} className="mt-1.5 w-full rounded-lg border border-slate-300 px-3 py-2.5 font-normal"><option value="">Choose footwear model</option>{products.map((product) => <option key={product.id} value={product.id}>{product.sku} · {product.name}</option>)}</select></label><label className="text-sm font-medium md:col-span-2">Custom specification / order notes<input required minLength={2} value={description} onChange={(e) => setDescription(e.target.value)} placeholder="e.g. Men's formal leather shoe, black" className="mt-1.5 w-full rounded-lg border border-slate-300 px-3 py-2.5 font-normal" /></label><label className="text-sm font-medium">Total pairs<input required type="number" min="1" value={quantity} onChange={(e) => setQuantity(e.target.value)} className="mt-1.5 w-full rounded-lg border border-slate-300 px-3 py-2.5 font-normal" /></label><label className="text-sm font-medium">Requested delivery date<input type="date" value={requestedDate} onChange={(e) => setRequestedDate(e.target.value)} className="mt-1.5 w-full rounded-lg border border-slate-300 px-3 py-2.5 font-normal" /></label><label className="text-sm font-medium md:col-span-2">Size breakdown <span className="font-normal text-slate-400">(format: size:quantity, comma separated)</span><input required value={sizes} onChange={(e) => setSizes(e.target.value)} className="mt-1.5 w-full rounded-lg border border-slate-300 px-3 py-2.5 font-normal" /></label><div className="md:col-span-2"><button disabled={loading || !products.length || !selectedProductId} className="rounded-lg bg-slate-900 px-5 py-3 text-sm font-semibold text-white disabled:opacity-50">Submit order for review</button></div></form></section>;
}
