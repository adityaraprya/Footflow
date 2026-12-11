"use client";

import { FormEvent, useCallback, useEffect, useMemo, useState } from "react";

type Product = { id: string; sku: string; name: string };
type Material = { id: string; sku: string; name: string; unit: string };
type Order = { id: string; order_number: string; status: string; committed_delivery_date?: string | null; items: { id: string; product_id?: string | null; quantity_pairs: number }[] };
type RouteStage = { id: string; stage_code: string; stage_name: string; sequence: number; estimated_minutes_per_pair: number };
type BomLine = { id: string; material_id: string; quantity_per_pair: number; wastage_percent: number };
type Configuration = { routing: RouteStage[]; bill_of_materials: BomLine[] };
type Requirements = { order_number: string; committed_delivery_date?: string | null; items: { order_item_id: string; product_id: string; quantity_pairs: number; estimated_labor_minutes: number; routing: { stage_name: string; sequence: number; estimated_minutes_per_pair: number }[] }[]; materials: { material_id: string; sku: string; material_name: string; unit: string; required_quantity: number }[] };
type MaterialReadiness = { ready: boolean; materials: { material_id: string; sku: string; name: string; unit: string; required_quantity: number; issued_to_order: number; reserved_for_order: number; available: number; to_reserve: number; shortage: number; low_stock: boolean; ready: boolean }[] };
type Plan = { id: string; order_item_id: string; planned_start_at: string; planned_end_at: string; estimated_labor_minutes: number; status: string; notes?: string | null };
const API = process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000";
const field = "mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm";

export default function PlanningPanel({ token, products, orders }: { token: string; products: Product[]; orders: Order[] }) {
  const [materials, setMaterials] = useState<Material[]>([]);
  const [productId, setProductId] = useState("");
  const [configuration, setConfiguration] = useState<Configuration | null>(null);
  const [orderId, setOrderId] = useState("");
  const [requirements, setRequirements] = useState<Requirements | null>(null);
  const [readiness, setReadiness] = useState<MaterialReadiness | null>(null);
  const [plans, setPlans] = useState<Plan[]>([]);
  const [stageCode, setStageCode] = useState("");
  const [stageName, setStageName] = useState("");
  const [stageMinutes, setStageMinutes] = useState("5");
  const [materialId, setMaterialId] = useState("");
  const [materialQuantity, setMaterialQuantity] = useState("1");
  const [wastage, setWastage] = useState("0");
  const [startAt, setStartAt] = useState("");
  const [endAt, setEndAt] = useState("");
  const [notes, setNotes] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  const eligibleOrders = useMemo(() => orders.filter(o => ["approved", "in_production"].includes(o.status)), [orders]);
  const call = useCallback(async (path: string, method = "GET", body?: unknown) => {
    const response = await fetch(`${API}/api/v1${path}`, {
      method, headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
      ...(body === undefined ? {} : { body: JSON.stringify(body) }),
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(data.detail || `Planning request failed (${response.status})`);
    return data;
  }, [token]);

  const loadConfiguration = useCallback(async (id: string) => {
    if (!id) { setConfiguration(null); return; }
    const config = await call(`/planning/products/${id}/configuration`);
    setConfiguration(config);
  }, [call]);

  const loadRequirements = useCallback(async (id: string) => {
    if (!id) { setRequirements(null); setReadiness(null); setPlans([]); return; }
    const [req, existingPlans, materialStatus] = await Promise.all([
      call(`/planning/orders/${id}/requirements`),
      call(`/planning/orders/${id}/plans`),
      call(`/inventory/orders/${id}/material-readiness`),
    ]);
    setRequirements(req); setPlans(existingPlans); setReadiness(materialStatus);
  }, [call]);

  useEffect(() => {
    call("/inventory/materials").then((items: Material[]) => {
      setMaterials(items);
      if (items.length) setMaterialId(items[0].id);
    }).catch((e) => setError(e.message));
  }, [call]);

  useEffect(() => {
    if (!productId) { setConfiguration(null); return; }
    loadConfiguration(productId).catch(e => setError(e.message));
  }, [productId, loadConfiguration]);

  useEffect(() => {
    if (!orderId) { setRequirements(null); setPlans([]); return; }
    loadRequirements(orderId).catch(e => { setRequirements(null); setError(e.message); });
  }, [orderId, loadRequirements]);

  async function run(action: () => Promise<void>) {
    setBusy(true); setError(""); setMessage("");
    try { await action(); }
    catch (e) { setError(e instanceof Error ? e.message : "Request failed"); }
    finally { setBusy(false); }
  }

  async function addStage(event: FormEvent) {
    event.preventDefault();
    await run(async () => {
      if (!productId) throw new Error("Choose a product first.");
      const sequence = (configuration?.routing.reduce((max, s) => Math.max(max, s.sequence), 0) || 0) + 1;
      await call(`/planning/products/${productId}/routing/stages`, "POST", {
        stage_code: stageCode, stage_name: stageName, sequence, estimated_minutes_per_pair: Number(stageMinutes),
      });
      await loadConfiguration(productId); setStageCode(""); setStageName(""); setMessage("Routing stage added.");
    });
  }

  async function addBom(event: FormEvent) {
    event.preventDefault();
    await run(async () => {
      if (!productId || !materialId) throw new Error("Choose a product and material first.");
      await call(`/planning/products/${productId}/bom`, "POST", {
        material_id: materialId, quantity_per_pair: Number(materialQuantity), wastage_percent: Number(wastage),
      });
      await loadConfiguration(productId); setMessage("BOM line added.");
    });
  }

  async function reserveBomMaterials() {
    await run(async () => {
      if (!orderId) throw new Error("Choose an approved order first.");
      const result = await call(`/inventory/orders/${orderId}/reserve-bom`, "POST");
      await loadRequirements(orderId);
      setMessage(result.created_count ? `${result.created_count} material reservations created.` : "All BOM requirements are already reserved or issued.");
    });
  }

  async function createPlans(event: FormEvent) {
    event.preventDefault();
    await run(async () => {
      if (!orderId || !requirements) throw new Error("Choose an order and load its requirements.");
      if (!startAt || !endAt || new Date(endAt) <= new Date(startAt)) throw new Error("Planned end must be after planned start.");
      await call(`/planning/orders/${orderId}/plans`, "POST", {
        planned_start_at: new Date(startAt).toISOString(), planned_end_at: new Date(endAt).toISOString(), notes: notes || null,
      });
      await loadRequirements(orderId); setMessage("Production plans created for all order items."); setNotes("");
    });
  }

  return <section className="space-y-5">
    <div><h2 className="text-xl font-semibold">Production planning</h2><p className="mt-1 text-sm text-slate-500">Configure product routing and material BOMs, then estimate and schedule approved orders.</p></div>
    {error && <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>}
    {message && <p role="status" className="rounded-lg bg-emerald-50 p-3 text-sm text-emerald-700">{message}</p>}

    <article className="rounded-xl border border-slate-200 bg-white p-5">
      <h3 className="font-semibold">Product configuration</h3>
      <label className="mt-3 block max-w-xl text-sm">Product<select value={productId} onChange={e => setProductId(e.target.value)} className={field}><option value="">Choose catalogue product</option>{products.map(p => <option key={p.id} value={p.id}>{p.sku} · {p.name}</option>)}</select></label>
      {productId && <>
        <div className="mt-5 grid gap-5 xl:grid-cols-2">
          <div className="rounded-lg bg-slate-50 p-4"><h4 className="font-medium">Production route</h4>
            <ol className="mt-3 space-y-2">{configuration?.routing.map(s => <li key={s.id} className="flex justify-between gap-3 rounded-md border border-slate-200 bg-white p-3 text-sm"><span>{s.sequence}. {s.stage_name}<span className="block text-xs text-slate-400">{s.stage_code}</span></span><span className="whitespace-nowrap text-slate-600">{s.estimated_minutes_per_pair} min / pair</span></li>)}</ol>
            {!configuration?.routing.length && <p className="mt-2 text-sm text-slate-500">No routing stages configured.</p>}
            <form onSubmit={addStage} className="mt-4 grid gap-2 sm:grid-cols-2">
              <label className="text-sm">Stage name<input required minLength={2} value={stageName} onChange={e => setStageName(e.target.value)} className={field} placeholder="e.g. Upper stitching" /></label>
              <label className="text-sm">Stage code<input required minLength={2} value={stageCode} onChange={e => setStageCode(e.target.value)} className={field} placeholder="upper_stitching" /></label>
              <label className="text-sm sm:col-span-2">Estimated minutes per pair<input required type="number" min="0.01" step="0.01" value={stageMinutes} onChange={e => setStageMinutes(e.target.value)} className={field} /></label>
              <button disabled={busy} className="rounded-lg bg-slate-900 px-3 py-2 text-sm font-semibold text-white sm:col-span-2">Add next route stage</button>
            </form>
          </div>
          <div className="rounded-lg bg-slate-50 p-4"><h4 className="font-medium">Bill of materials</h4>
            <div className="mt-3 space-y-2">{configuration?.bill_of_materials.map(line => { const m = materials.find(x => x.id === line.material_id); return <div key={line.id} className="rounded-md border border-slate-200 bg-white p-3 text-sm"><span className="font-medium">{m?.sku || "Material"} · {m?.name || line.material_id}</span><span className="block text-xs text-slate-500">{line.quantity_per_pair} {m?.unit || ""} / pair · {line.wastage_percent}% wastage</span></div>; })}</div>
            {!configuration?.bill_of_materials.length && <p className="mt-2 text-sm text-slate-500">No BOM lines configured.</p>}
            <form onSubmit={addBom} className="mt-4 grid gap-2">
              <label className="text-sm">Material<select required value={materialId} onChange={e => setMaterialId(e.target.value)} className={field}><option value="">Choose material</option>{materials.map(m => <option key={m.id} value={m.id}>{m.sku} · {m.name}</option>)}</select></label>
              <div className="grid grid-cols-2 gap-2"><label className="text-sm">Quantity per pair<input required type="number" min="0.0001" step="0.0001" value={materialQuantity} onChange={e => setMaterialQuantity(e.target.value)} className={field} /></label><label className="text-sm">Wastage %<input required type="number" min="0" max="100" step="0.1" value={wastage} onChange={e => setWastage(e.target.value)} className={field} /></label></div>
              <button disabled={busy || !materials.length} className="rounded-lg bg-slate-900 px-3 py-2 text-sm font-semibold text-white">Add BOM material</button>
            </form>
          </div>
        </div>
      </>}
      {!products.length && <p className="mt-3 text-sm text-amber-700">Add catalogue products before configuring production.</p>}
    </article>

    <article className="rounded-xl border border-slate-200 bg-white p-5">
      <h3 className="font-semibold">Order requirements & production plan</h3>
      <label className="mt-3 block max-w-xl text-sm">Approved / in-production order<select value={orderId} onChange={e => setOrderId(e.target.value)} className={field}><option value="">Choose order</option>{eligibleOrders.map(o => <option key={o.id} value={o.id}>{o.order_number} · {o.status}</option>)}</select></label>
      {requirements && <>
        <div className="mt-4 grid gap-3 sm:grid-cols-3">
          <div className="rounded-lg bg-slate-50 p-3"><p className="text-xs text-slate-500">Order</p><p className="font-semibold">{requirements.order_number}</p></div>
          <div className="rounded-lg bg-slate-50 p-3"><p className="text-xs text-slate-500">Total pairs</p><p className="font-semibold">{requirements.items.reduce((n, i) => n + i.quantity_pairs, 0)}</p></div>
          <div className="rounded-lg bg-slate-50 p-3"><p className="text-xs text-slate-500">Estimated labour</p><p className="font-semibold">{requirements.items.reduce((n, i) => n + i.estimated_labor_minutes, 0).toLocaleString()} minutes</p></div>
        </div>
        <div className="mt-4 grid gap-4 xl:grid-cols-2">
          <div><div className="flex flex-wrap items-center justify-between gap-2"><h4 className="text-sm font-semibold">Material requirements & availability</h4><button type="button" onClick={reserveBomMaterials} disabled={busy || !readiness?.ready || !readiness.materials.length} className="rounded-lg bg-slate-900 px-3 py-2 text-xs font-semibold text-white disabled:opacity-40">Reserve required materials</button></div><div className="mt-2 overflow-x-auto"><table className="w-full text-left text-sm"><thead className="text-xs text-slate-500"><tr><th className="py-2">Material</th><th>Required</th><th>Available now</th><th>Shortage</th></tr></thead><tbody>{requirements.materials.map(m => { const stock = readiness?.materials.find(x => x.material_id === m.material_id); return <tr key={m.material_id} className="border-t border-slate-100"><td className="py-2">{m.sku} · {m.material_name}</td><td>{m.required_quantity.toLocaleString()} {m.unit}</td><td>{stock ? stock.available.toLocaleString() : "—"} {m.unit}</td><td className={stock?.shortage ? "font-semibold text-red-700" : "text-emerald-700"}>{stock ? stock.shortage.toLocaleString() : "—"} {m.unit}</td></tr>; })}</tbody></table>{!requirements.materials.length && <p className="py-3 text-sm text-slate-500">No material requirements.</p>}</div>{readiness && <p className={`mt-3 rounded-lg p-3 text-xs ${readiness.ready ? "bg-emerald-50 text-emerald-800" : "bg-amber-50 text-amber-800"}`}>{readiness.ready ? "Material requirements can be fully reserved from available stock." : "Stock shortage detected. No BOM reservations will be created until all required materials are available."} Existing reservations and issued quantities are included in this calculation.</p>}</div>
          <div><h4 className="text-sm font-semibold">Order item routing & labour</h4><div className="mt-2 space-y-2">{requirements.items.map(item => <div key={item.order_item_id} className="rounded-lg border border-slate-200 p-3 text-sm"><p className="font-medium">{item.quantity_pairs} pairs · {item.estimated_labor_minutes.toLocaleString()} labour minutes</p><p className="mt-1 text-xs text-slate-500">{item.routing.map(s => s.stage_name).join(" → ")}</p></div>)}</div></div>
        </div>
        {plans.length > 0 ? <div className="mt-5 rounded-lg border border-emerald-200 bg-emerald-50 p-4"><h4 className="font-semibold">Existing production plans</h4><div className="mt-2 space-y-2">{plans.map(p => <div key={p.id} className="flex flex-wrap justify-between gap-2 text-sm"><span>{new Date(p.planned_start_at).toLocaleString()} – {new Date(p.planned_end_at).toLocaleString()}</span><span>{p.estimated_labor_minutes.toLocaleString()} labour min · {p.status}</span></div>)}</div><p className="mt-2 text-xs text-slate-600">A plan already exists for this order; the API prevents duplicate plans.</p></div> :
          <form onSubmit={createPlans} className="mt-5 rounded-lg bg-slate-50 p-4"><h4 className="font-semibold">Create plan for all order items</h4><div className="mt-3 grid gap-3 sm:grid-cols-2"><label className="text-sm">Planned start<input required type="datetime-local" value={startAt} onChange={e => setStartAt(e.target.value)} className={field} /></label><label className="text-sm">Planned end<input required type="datetime-local" value={endAt} onChange={e => setEndAt(e.target.value)} className={field} /></label></div><label className="mt-3 block text-sm">Planning note (optional)<input value={notes} onChange={e => setNotes(e.target.value)} className={field} /></label><button disabled={busy} className="mt-3 rounded-lg bg-slate-900 px-4 py-2.5 text-sm font-semibold text-white">Create production plan</button></form>}
      </>}
      {!eligibleOrders.length && <p className="mt-4 text-sm text-slate-500">No approved or in-production orders are available to plan.</p>}
    </article>
    <p className="text-xs text-slate-400">Planning currently records estimated labour and manual date windows. It does not reserve stock or calculate machine, workstation, shift or operator capacity.</p>
  </section>;
}
