"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";

type Material = { id: string; sku: string; name: string; category: string; unit: string; leather_type?: string | null; colour?: string | null; grade?: string | null; reorder_level: number; is_active: boolean };
type Supplier = { id: string; name: string; is_active: boolean };
type Stock = { material_id: string; sku: string; name: string; category: string; unit: string; on_hand: number; reserved: number; available: number; reorder_level: number; low_stock: boolean };
type Reservation = { id: string; material_id: string; order_id: string; quantity: number; issued_quantity: number; status: string; notes?: string | null };

const API = process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000";
const field = "mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm";

export default function InventoryPanel({ token }: { token: string }) {
  const [materials, setMaterials] = useState<Material[]>([]);
  const [suppliers, setSuppliers] = useState<Supplier[]>([]);
  const [stock, setStock] = useState<Stock[]>([]);
  const [reservations, setReservations] = useState<Reservation[]>([]);
  const [sku, setSku] = useState("");
  const [name, setName] = useState("");
  const [category, setCategory] = useState("leather");
  const [unit, setUnit] = useState("sq_ft");
  const [reorderLevel, setReorderLevel] = useState("0");
  const [leatherType, setLeatherType] = useState("");
  const [colour, setColour] = useState("");
  const [grade, setGrade] = useState("");
  const [receiptMaterial, setReceiptMaterial] = useState("");
  const [receiptQuantity, setReceiptQuantity] = useState("");
  const [receiptSupplier, setReceiptSupplier] = useState("");
  const [receiptCost, setReceiptCost] = useState("");
  const [orderId, setOrderId] = useState("");
  const [reserveMaterial, setReserveMaterial] = useState("");
  const [reserveQuantity, setReserveQuantity] = useState("");
  const [issueAmounts, setIssueAmounts] = useState<Record<string, string>>({});
  const [supplierName, setSupplierName] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  const call = useCallback(async (path: string, method = "GET", body?: unknown) => {
    const response = await fetch(`${API}/api/v1/inventory${path}`, {
      method,
      headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
      ...(body === undefined ? {} : { body: JSON.stringify(body) }),
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(data.detail || `Inventory request failed (${response.status})`);
    return data;
  }, [token]);

  const refresh = useCallback(async () => {
    const [m, s, st, r] = await Promise.all([
      call("/materials"), call("/suppliers"), call("/stock"), call("/reservations"),
    ]);
    setMaterials(m); setSuppliers(s); setStock(st); setReservations(r);
    if (!receiptMaterial && m.length) setReceiptMaterial(m[0].id);
    if (!reserveMaterial && m.length) setReserveMaterial(m[0].id);
  }, [call, receiptMaterial, reserveMaterial]);

  useEffect(() => { refresh().catch((e) => setError(e.message)); }, [refresh]);

  async function runAction(action: () => Promise<void>) {
    setBusy(true); setError(""); setMessage("");
    try { await action(); await refresh(); }
    catch (e) { setError(e instanceof Error ? e.message : "Request failed"); }
    finally { setBusy(false); }
  }

  async function submit(event: FormEvent, action: () => Promise<void>) {
    event.preventDefault();
    await runAction(action);
  }

  return <section className="space-y-5">
    <div className="flex flex-wrap items-end justify-between gap-3"><div><h2 className="text-xl font-semibold">Inventory & materials</h2><p className="mt-1 text-sm text-slate-500">Manage factory stock, supplier receipts and order reservations.</p></div><button onClick={() => refresh().catch((e) => setError(e.message))} className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm">Refresh stock</button></div>
    {error && <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>}
    {message && <p role="status" className="rounded-lg bg-emerald-50 p-3 text-sm text-emerald-700">{message}</p>}
    <div className="grid gap-3 sm:grid-cols-3">
      <article className="rounded-xl border border-slate-200 bg-white p-4"><p className="text-xs text-slate-500">Material SKUs</p><p className="mt-2 text-2xl font-semibold">{materials.length}</p></article>
      <article className="rounded-xl border border-slate-200 bg-white p-4"><p className="text-xs text-slate-500">Low-stock items</p><p className="mt-2 text-2xl font-semibold">{stock.filter(x => x.low_stock).length}</p></article>
      <article className="rounded-xl border border-slate-200 bg-white p-4"><p className="text-xs text-slate-500">Active reservations</p><p className="mt-2 text-2xl font-semibold">{reservations.filter(x => x.status === "active").length}</p></article>
    </div>
    <div className="grid gap-5 xl:grid-cols-2">
      <article className="rounded-xl border border-slate-200 bg-white p-5">
        <h3 className="font-semibold">Add material SKU</h3>
        <form className="mt-4 grid gap-3 sm:grid-cols-2" onSubmit={(e) => submit(e, async () => { await call("/materials", "POST", { sku, name, category, unit, reorder_level: Number(reorderLevel), leather_type: leatherType || null, colour: colour || null, grade: grade || null }); setSku(""); setName(""); setMessage("Material created."); })}>
          <label className="text-sm">SKU<input required value={sku} onChange={e => setSku(e.target.value)} className={field} /></label>
          <label className="text-sm">Material name<input required value={name} onChange={e => setName(e.target.value)} className={field} /></label>
          <label className="text-sm">Category<select value={category} onChange={e => setCategory(e.target.value)} className={field}>{["leather","sole","adhesive","thread","accessory","packaging","other"].map(x => <option key={x}>{x}</option>)}</select></label>
          <label className="text-sm">Stock unit<input required value={unit} onChange={e => setUnit(e.target.value)} placeholder="sq_ft, pair, kg, roll" className={field} /></label>
          <label className="text-sm">Reorder level<input type="number" min="0" step="0.001" value={reorderLevel} onChange={e => setReorderLevel(e.target.value)} className={field} /></label>
          <label className="text-sm">Leather type<input value={leatherType} onChange={e => setLeatherType(e.target.value)} className={field} /></label>
          <label className="text-sm">Colour<input value={colour} onChange={e => setColour(e.target.value)} className={field} /></label>
          <label className="text-sm">Grade<input value={grade} onChange={e => setGrade(e.target.value)} className={field} /></label>
          <button disabled={busy} className="rounded-lg bg-slate-900 px-4 py-2.5 text-sm font-semibold text-white sm:col-span-2 disabled:opacity-50">Create material</button>
        </form>
      </article>
      <article className="rounded-xl border border-slate-200 bg-white p-5">
        <h3 className="font-semibold">Receive stock</h3>
        <form className="mt-4 grid gap-3" onSubmit={(e) => submit(e, async () => { await call("/receipts", "POST", { material_id: receiptMaterial, quantity: Number(receiptQuantity), supplier_id: receiptSupplier || null, unit_cost: receiptCost ? Number(receiptCost) : null }); setReceiptQuantity(""); setReceiptCost(""); setMessage("Stock receipt recorded."); })}>
          <label className="text-sm">Material<select required value={receiptMaterial} onChange={e => setReceiptMaterial(e.target.value)} className={field}>{materials.map(m => <option key={m.id} value={m.id}>{m.sku} · {m.name}</option>)}</select></label>
          <div className="grid gap-3 sm:grid-cols-2"><label className="text-sm">Quantity<input required type="number" min="0.001" step="0.001" value={receiptQuantity} onChange={e => setReceiptQuantity(e.target.value)} className={field} /></label><label className="text-sm">Unit cost (optional)<input type="number" min="0" step="0.0001" value={receiptCost} onChange={e => setReceiptCost(e.target.value)} className={field} /></label></div>
          <label className="text-sm">Supplier (optional)<select value={receiptSupplier} onChange={e => setReceiptSupplier(e.target.value)} className={field}><option value="">Not specified</option>{suppliers.map(s => <option key={s.id} value={s.id}>{s.name}</option>)}</select></label>
          <button disabled={busy || !materials.length} className="rounded-lg bg-slate-900 px-4 py-2.5 text-sm font-semibold text-white disabled:opacity-50">Record receipt</button>
        </form>
        <div className="mt-5 border-t border-slate-100 pt-4"><h4 className="text-sm font-semibold">Add supplier</h4><form className="mt-2 flex gap-2" onSubmit={(e) => submit(e, async () => { await call("/suppliers", "POST", { name: supplierName }); setSupplierName(""); setMessage("Supplier created."); })}><input required minLength={2} value={supplierName} onChange={e => setSupplierName(e.target.value)} placeholder="Supplier business name" className={field} /><button disabled={busy} className="shrink-0 rounded-lg border border-slate-300 px-3 text-sm">Add</button></form></div>
      </article>
    </div>
    <article className="rounded-xl border border-slate-200 bg-white p-5">
      <h3 className="font-semibold">Current stock</h3><div className="mt-3 overflow-x-auto"><table className="w-full min-w-[680px] text-left text-sm"><thead className="text-xs text-slate-500"><tr><th className="py-2">Material</th><th>Category</th><th>On hand</th><th>Reserved</th><th>Available</th><th>Reorder level</th><th>Status</th></tr></thead><tbody>{stock.map(s => <tr key={s.material_id} className="border-t border-slate-100"><td className="py-3"><span className="font-medium">{s.name}</span><span className="block text-xs text-slate-400">{s.sku}</span></td><td className="capitalize">{s.category}</td><td>{s.on_hand} {s.unit}</td><td>{s.reserved}</td><td className="font-semibold">{s.available}</td><td>{s.reorder_level}</td><td><span className={s.low_stock ? "rounded-full bg-amber-50 px-2 py-1 text-xs text-amber-800" : "rounded-full bg-emerald-50 px-2 py-1 text-xs text-emerald-800"}>{s.low_stock ? "Low stock" : "In range"}</span></td></tr>)}</tbody></table>{!stock.length && <p className="py-6 text-center text-sm text-slate-500">No materials yet. Create a material SKU to begin.</p>}</div>
    </article>
    <div className="grid gap-5 xl:grid-cols-2">
      <article className="rounded-xl border border-slate-200 bg-white p-5"><h3 className="font-semibold">Reserve materials for an order</h3><form className="mt-3 grid gap-3" onSubmit={(e) => submit(e, async () => { await call("/reservations", "POST", { material_id: reserveMaterial, order_id: orderId.trim(), quantity: Number(reserveQuantity) }); setReserveQuantity(""); setMessage("Material reserved against order."); })}>
        <label className="text-sm">Order ID<input required value={orderId} onChange={e => setOrderId(e.target.value)} placeholder="Paste approved order UUID" className={field} /></label>
        <label className="text-sm">Material<select required value={reserveMaterial} onChange={e => setReserveMaterial(e.target.value)} className={field}>{materials.map(m => <option key={m.id} value={m.id}>{m.sku} · {m.name}</option>)}</select></label>
        <label className="text-sm">Quantity<input required type="number" min="0.001" step="0.001" value={reserveQuantity} onChange={e => setReserveQuantity(e.target.value)} className={field} /></label>
        <button disabled={busy || !materials.length} className="rounded-lg bg-slate-900 px-4 py-2.5 text-sm font-semibold text-white disabled:opacity-50">Reserve stock</button>
      </form></article>
      <article className="rounded-xl border border-slate-200 bg-white p-5"><h3 className="font-semibold">Reservations & material issue</h3><div className="mt-3 space-y-3">{reservations.map(r => { const material = materials.find(m => m.id === r.material_id); const remaining = r.quantity - r.issued_quantity; return <div key={r.id} className="rounded-lg border border-slate-200 p-3"><div className="flex flex-wrap justify-between gap-2"><span className="text-sm font-semibold">{material?.sku || "Material"} · {r.status}</span><span className="text-xs text-slate-500">{r.issued_quantity} / {r.quantity} issued</span></div><p className="mt-1 break-all text-xs text-slate-400">Order {r.order_id}</p>{r.status === "active" && <div className="mt-2 flex flex-wrap gap-2"><input type="number" min="0.001" max={remaining} step="0.001" value={issueAmounts[r.id] || ""} onChange={e => setIssueAmounts(v => ({ ...v, [r.id]: e.target.value }))} placeholder={`Issue up to ${remaining}`} className="min-w-0 flex-1 rounded-md border border-slate-300 px-2 py-1.5 text-sm" /><button disabled={busy || !issueAmounts[r.id]} onClick={() => runAction(async () => { await call("/issues", "POST", { reservation_id: r.id, quantity: Number(issueAmounts[r.id]) }); setIssueAmounts(v => ({ ...v, [r.id]: "" })); setMessage("Material issue recorded."); })} className="rounded-md bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white">Issue</button><button disabled={busy} onClick={() => submit({ preventDefault() {} } as FormEvent, async () => { await call(`/reservations/${r.id}/release`, "POST"); setMessage("Reservation released."); })} className="rounded-md border border-slate-300 px-3 py-1.5 text-xs">Release</button></div>}</div>; })}{!reservations.length && <p className="py-5 text-sm text-slate-500">No reservations recorded.</p>}</div></article>
    </div>
  </section>;
}
