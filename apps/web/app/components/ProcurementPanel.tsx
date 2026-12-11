"use client";

import { useCallback, useEffect, useState } from "react";

type Supplier = { id: string; name: string };
type Material = { id: string; sku: string; name: string; unit: string };
type QuoteLine = { id: string; material_id: string; unit_price: number; minimum_order_quantity: number };
type Quote = { id: string; quotation_number: string; supplier_id: string; status: string; valid_until?: string | null; lines: QuoteLine[] };
type POLine = { id: string; material_id: string; ordered_quantity: number; received_quantity: number; unit_price: number };
type PO = { id: string; po_number: string; supplier_id: string; quotation_id?: string | null; status: string; lines: POLine[] };
type Performance = { supplier_id: string; supplier_name: string; purchase_orders: number; ordered_value: number; received_quantity: number; rejected_quantity: number; rejection_rate_percent: number };
const API = process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000";
const inputClass = "mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm";

export default function ProcurementPanel({ token, role }: { token: string; role: string }) {
  const [suppliers, setSuppliers] = useState<Supplier[]>([]);
  const [materials, setMaterials] = useState<Material[]>([]);
  const [quotes, setQuotes] = useState<Quote[]>([]);
  const [orders, setOrders] = useState<PO[]>([]);
  const [performance, setPerformance] = useState<Performance[]>([]);
  const [supplierId, setSupplierId] = useState("");
  const [materialId, setMaterialId] = useState("");
  const [quoteNumber, setQuoteNumber] = useState("");
  const [unitPrice, setUnitPrice] = useState("0");
  const [minimumQty, setMinimumQty] = useState("0");
  const [leadDays, setLeadDays] = useState("7");
  const [selectedQuote, setSelectedQuote] = useState("");
  const [poQuantity, setPoQuantity] = useState("");
  const [expectedDate, setExpectedDate] = useState("");
  const [selectedPO, setSelectedPO] = useState("");
  const [receiptQty, setReceiptQty] = useState("");
  const [acceptedQty, setAcceptedQty] = useState("");
  const [deliveryNote, setDeliveryNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const call = useCallback(async (path: string, method = "GET", body?: unknown) => {
    const response = await fetch(`${API}/api/v1${path}`, {
      method,
      headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
      ...(body === undefined ? {} : { body: JSON.stringify(body) }),
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(data.detail || `Procurement request failed (${response.status})`);
    return data;
  }, [token]);

  const refresh = useCallback(async () => {
    const [s, m, q, p, perf] = await Promise.all([
      call("/inventory/suppliers"), call("/inventory/materials"),
      call("/procurement/quotations"), call("/procurement/purchase-orders"),
      call("/procurement/supplier-performance"),
    ]);
    setSuppliers(s); setMaterials(m); setQuotes(q); setOrders(p); setPerformance(perf);
    if (!supplierId && s.length) setSupplierId(s[0].id);
    if (!materialId && m.length) setMaterialId(m[0].id);
  }, [call, supplierId, materialId]);

  useEffect(() => { refresh().catch(e => setError(e.message)); }, [refresh]);

  async function run(action: () => Promise<void>) {
    setBusy(true); setError(""); setNotice("");
    try { await action(); } catch (e) { setError(e instanceof Error ? e.message : "Request failed"); }
    finally { setBusy(false); }
  }

  const quote = quotes.find(q => q.id === selectedQuote);
  const quoteLine = quote?.lines.find(line => line.material_id === materialId);
  const po = orders.find(p => p.id === selectedPO);
  const outstandingLine = po?.lines.find(line => line.received_quantity < line.ordered_quantity);

  return <section className="space-y-5">
    <div><h2 className="text-xl font-semibold">Procurement & supplier management</h2><p className="mt-1 text-sm text-slate-500">Compare supplier quotations, prepare purchase orders, approve commitments and receive accepted stock into inventory.</p></div>
    {error && <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>}
    {notice && <p role="status" className="rounded-lg bg-emerald-50 p-3 text-sm text-emerald-700">{notice}</p>}

    <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
      <article className="rounded-xl border border-slate-200 bg-white p-4"><p className="text-xs text-slate-500">Suppliers</p><p className="mt-1 text-2xl font-semibold">{suppliers.length}</p></article>
      <article className="rounded-xl border border-slate-200 bg-white p-4"><p className="text-xs text-slate-500">Quotations</p><p className="mt-1 text-2xl font-semibold">{quotes.length}</p></article>
      <article className="rounded-xl border border-slate-200 bg-white p-4"><p className="text-xs text-slate-500">Purchase orders</p><p className="mt-1 text-2xl font-semibold">{orders.length}</p></article>
      <article className="rounded-xl border border-slate-200 bg-white p-4"><p className="text-xs text-slate-500">Awaiting approval</p><p className="mt-1 text-2xl font-semibold">{orders.filter(p => p.status === "draft").length}</p></article>
    </div>

    <div className="grid gap-4 xl:grid-cols-2">
      <article className="rounded-xl border border-slate-200 bg-white p-5">
        <h3 className="font-semibold">Record supplier quotation</h3>
        <p className="mt-1 text-xs text-slate-500">Enter a supplier quote for one material; additional materials can be recorded in separate quotes.</p>
        <div className="mt-3 grid gap-3 sm:grid-cols-2">
          <label className="text-sm">Supplier<select className={inputClass} value={supplierId} onChange={e => setSupplierId(e.target.value)}><option value="">Choose supplier</option>{suppliers.map(s => <option key={s.id} value={s.id}>{s.name}</option>)}</select></label>
          <label className="text-sm">Quotation number<input className={inputClass} value={quoteNumber} onChange={e => setQuoteNumber(e.target.value)} placeholder="Supplier reference"/></label>
          <label className="text-sm">Material<select className={inputClass} value={materialId} onChange={e => setMaterialId(e.target.value)}><option value="">Choose material</option>{materials.map(m => <option key={m.id} value={m.id}>{m.sku} · {m.name}</option>)}</select></label>
          <label className="text-sm">Unit price<input className={inputClass} type="number" min="0" step="0.0001" value={unitPrice} onChange={e => setUnitPrice(e.target.value)}/></label>
          <label className="text-sm">Minimum order quantity<input className={inputClass} type="number" min="0" step="0.001" value={minimumQty} onChange={e => setMinimumQty(e.target.value)}/></label>
          <label className="text-sm">Lead time (days)<input className={inputClass} type="number" min="0" value={leadDays} onChange={e => setLeadDays(e.target.value)}/></label>
        </div>
        <button disabled={busy || !supplierId || !materialId || quoteNumber.trim().length < 2 || Number(unitPrice) < 0} onClick={() => run(async () => {
          await call("/procurement/quotations", "POST", {
            supplier_id: supplierId, quotation_number: quoteNumber,
            lead_time_days: Number(leadDays),
            lines: [{ material_id: materialId, unit_price: Number(unitPrice), minimum_order_quantity: Number(minimumQty), lead_time_days: Number(leadDays) }],
          });
          setQuoteNumber(""); await refresh(); setNotice("Supplier quotation recorded.");
        })} className="mt-4 rounded-lg bg-slate-900 px-4 py-2.5 text-sm font-semibold text-white disabled:opacity-40">Save quotation</button>
      </article>

      <article className="rounded-xl border border-slate-200 bg-white p-5">
        <h3 className="font-semibold">Prepare purchase order</h3>
        <p className="mt-1 text-xs text-slate-500">Purchase orders remain drafts until approved by an administrator.</p>
        <div className="mt-3 space-y-3">
          <label className="block text-sm">Supplier quotation<select className={inputClass} value={selectedQuote} onChange={e => { setSelectedQuote(e.target.value); const q = quotes.find(x => x.id === e.target.value); if (q) { setSupplierId(q.supplier_id); if (q.lines[0]) { setMaterialId(q.lines[0].material_id); setUnitPrice(String(q.lines[0].unit_price)); } } }}><option value="">Choose quotation</option>{quotes.map(q => <option key={q.id} value={q.id}>{q.quotation_number} · {suppliers.find(s => s.id === q.supplier_id)?.name || "Supplier"}</option>)}</select></label>
          {quote && <div className="rounded-lg bg-slate-50 p-3 text-sm"><p>Supplier: <b>{suppliers.find(s => s.id === quote.supplier_id)?.name}</b></p><p className="mt-1 text-xs text-slate-500">{quote.lines.length} quoted material(s). Select a material and quantity below.</p></div>}
          <label className="block text-sm">Quoted material<select className={inputClass} value={materialId} onChange={e => { setMaterialId(e.target.value); const line = quote?.lines.find(x => x.material_id === e.target.value); if (line) setUnitPrice(String(line.unit_price)); }}><option value="">Choose material</option>{(quote?.lines || []).map(line => <option key={line.id} value={line.material_id}>{materials.find(m => m.id === line.material_id)?.name || line.material_id} · {line.unit_price}/unit</option>)}</select></label>
          <label className="block text-sm">Order quantity<input className={inputClass} type="number" min="0.001" step="0.001" value={poQuantity} onChange={e => setPoQuantity(e.target.value)} placeholder="Quantity"/></label>
          <label className="block text-sm">Expected delivery date<input className={inputClass} type="date" value={expectedDate} onChange={e => setExpectedDate(e.target.value)}/></label>
          <button disabled={busy || !quote || !quoteLine || Number(poQuantity) <= 0 || Number(poQuantity) < quoteLine.minimum_order_quantity} onClick={() => run(async () => {
            await call("/procurement/purchase-orders", "POST", {
              supplier_id: quote!.supplier_id, quotation_id: quote!.id,
              expected_delivery_at: expectedDate ? new Date(`${expectedDate}T00:00:00`).toISOString() : null,
              lines: [{ material_id: materialId, quotation_line_id: quoteLine!.id, ordered_quantity: Number(poQuantity), unit_price: quoteLine!.unit_price }],
            });
            setPoQuantity(""); await refresh(); setNotice("Draft purchase order created. Admin approval is required before receipt.");
          })} className="rounded-lg bg-slate-900 px-4 py-2.5 text-sm font-semibold text-white disabled:opacity-40">Create draft PO</button>
        </div>
      </article>
    </div>

    <article className="rounded-xl border border-slate-200 bg-white p-5">
      <div className="flex items-center justify-between gap-3"><h3 className="font-semibold">Purchase order register</h3><button onClick={() => refresh().catch(e => setError(e.message))} className="text-sm font-medium text-blue-700">Refresh</button></div>
      <div className="mt-3 overflow-x-auto"><table className="w-full min-w-[650px] text-left text-sm"><thead className="border-b text-xs text-slate-500"><tr><th className="py-2">PO number</th><th>Supplier</th><th>Status</th><th>Lines</th><th>Action</th></tr></thead><tbody className="divide-y">{orders.map(p => <tr key={p.id}><td className="py-3 font-mono">{p.po_number}</td><td>{suppliers.find(s => s.id === p.supplier_id)?.name || "—"}</td><td><span className="rounded-full bg-slate-100 px-2 py-1 text-xs capitalize">{p.status.replaceAll("_", " ")}</span></td><td>{p.lines.length}</td><td className="space-x-2 whitespace-nowrap"><button onClick={() => setSelectedPO(p.id)} className="text-blue-700">Receive</button>{role === "admin" && p.status === "draft" && <button disabled={busy} onClick={() => run(async () => { await call(`/procurement/purchase-orders/${p.id}/approval`, "POST", { decision: "approve" }); await refresh(); setNotice(`${p.po_number} approved.`); })} className="text-emerald-700">Approve</button>}</td></tr>)}</tbody></table>{!orders.length && <p className="py-6 text-center text-sm text-slate-500">No purchase orders yet.</p>}</div>
    </article>

    {po && <article className="rounded-xl border border-slate-200 bg-white p-5">
      <h3 className="font-semibold">Goods receipt — {po.po_number}</h3>
      <p className="mt-1 text-xs text-slate-500">Record received and accepted quantities. Rejected quantity is excluded from available inventory.</p>
      <div className="mt-3 grid gap-3 md:grid-cols-2">
        <label className="text-sm">PO line<select className={inputClass} value={outstandingLine?.id || ""} onChange={e => { const line = po.lines.find(x => x.id === e.target.value); setReceiptQty(line ? String(line.ordered_quantity - line.received_quantity) : ""); setAcceptedQty(line ? String(line.ordered_quantity - line.received_quantity) : ""); }}><option value="">Choose outstanding line</option>{po.lines.filter(x => x.received_quantity < x.ordered_quantity).map(line => <option key={line.id} value={line.id}>{materials.find(m => m.id === line.material_id)?.name || line.material_id} · outstanding {line.ordered_quantity - line.received_quantity}</option>)}</select></label>
        <label className="text-sm">Supplier delivery note<input className={inputClass} value={deliveryNote} onChange={e => setDeliveryNote(e.target.value)} placeholder="Delivery note / challan"/></label>
        <label className="text-sm">Quantity received<input className={inputClass} type="number" min="0.001" step="0.001" value={receiptQty} onChange={e => setReceiptQty(e.target.value)}/></label>
        <label className="text-sm">Quantity accepted<input className={inputClass} type="number" min="0" step="0.001" value={acceptedQty} onChange={e => setAcceptedQty(e.target.value)}/></label>
      </div>
      <button disabled={busy || !outstandingLine || !["approved", "partially_received"].includes(po.status) || Number(receiptQty) <= 0 || Number(acceptedQty) < 0 || Number(acceptedQty) > Number(receiptQty)} onClick={() => run(async () => {
        await call(`/procurement/purchase-orders/${po.id}/receipts`, "POST", {
          supplier_delivery_note: deliveryNote || null,
          lines: [{ purchase_order_line_id: outstandingLine!.id, received_quantity: Number(receiptQty), accepted_quantity: Number(acceptedQty) }],
        });
        setDeliveryNote(""); setReceiptQty(""); setAcceptedQty(""); await refresh(); setNotice("Goods receipt posted. Accepted quantity has been added to stock.");
      })} className="mt-4 rounded-lg bg-slate-900 px-4 py-2.5 text-sm font-semibold text-white disabled:opacity-40">Post goods receipt (GRN)</button>
    </article>}

    <article className="rounded-xl border border-slate-200 bg-white p-5">
      <h3 className="font-semibold">Supplier performance</h3>
      <div className="mt-3 overflow-x-auto"><table className="w-full min-w-[620px] text-left text-sm"><thead className="border-b text-xs text-slate-500"><tr><th className="py-2">Supplier</th><th>POs</th><th>Ordered value</th><th>Received</th><th>Rejected</th><th>Reject %</th></tr></thead><tbody className="divide-y">{performance.map(p => <tr key={p.supplier_id}><td className="py-3 font-medium">{p.supplier_name}</td><td>{p.purchase_orders}</td><td>{p.ordered_value.toFixed(2)}</td><td>{p.received_quantity}</td><td>{p.rejected_quantity}</td><td>{p.rejection_rate_percent.toFixed(1)}%</td></tr>)}</tbody></table>{!performance.length && <p className="py-6 text-center text-sm text-slate-500">Supplier performance will appear after purchase activity.</p>}</div>
    </article>
  </section>;
}
