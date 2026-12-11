"use client";

import { useCallback, useEffect, useState } from "react";

type Order = { id: string; order_number: string; status: string };
type Pair = { id: string; pair_code: string; size: string; status: string };
type TrackingEvent = { id: string; event_code: string; description: string; location?: string | null; occurred_at: string };
type Shipment = {
  id: string; shipment_number: string; order_id: string; order_number: string;
  carrier: string; tracking_number?: string | null; dispatch_reference?: string | null;
  status: string; notes?: string | null; dispatched_at: string; delivered_at?: string | null;
  pairs: { pair_code: string; size: string; status: string }[]; events: TrackingEvent[];
};
const API = process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000";
const field = "mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm";

export default function ShipmentPanel({ token, orders, role }: { token: string; orders: Order[]; role: string }) {
  const factory = role !== "buyer";
  const [shipments, setShipments] = useState<Shipment[]>([]);
  const [orderId, setOrderId] = useState("");
  const [pairs, setPairs] = useState<Pair[]>([]);
  const [selected, setSelected] = useState<string[]>([]);
  const [carrier, setCarrier] = useState("");
  const [tracking, setTracking] = useState("");
  const [reference, setReference] = useState("");
  const [eventCode, setEventCode] = useState("in_transit");
  const [description, setDescription] = useState("");
  const [location, setLocation] = useState("");
  const [activeShipment, setActiveShipment] = useState("");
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
    if (!response.ok) throw new Error(data.detail || `Shipment request failed (${response.status})`);
    return data;
  }, [token]);

  const refresh = useCallback(async () => {
    setShipments(await call("/shipments"));
  }, [call]);

  useEffect(() => { refresh().catch(e => setError(e.message)); }, [refresh]);
  useEffect(() => {
    if (!orderId || !factory) { setPairs([]); setSelected([]); return; }
    call(`/production/orders/${orderId}/pairs`).then((rows: Pair[]) => setPairs(rows))
      .catch(e => setError(e.message));
  }, [orderId, call, factory]);

  async function run(action: () => Promise<void>) {
    setBusy(true); setError(""); setNotice("");
    try { await action(); } catch (e) { setError(e instanceof Error ? e.message : "Request failed"); }
    finally { setBusy(false); }
  }

  const availableOrders = orders.filter(o => ["in_production", "partially_dispatched"].includes(o.status));
  const selectedShipment = shipments.find(s => s.id === activeShipment) || null;

  return <section className="space-y-5">
    <div><h2 className="text-xl font-semibold">Dispatch & shipment tracking</h2><p className="mt-1 text-sm text-slate-500">Allocate packed individual pairs to shipments and maintain a buyer-visible delivery history.</p></div>
    {error && <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>}
    {notice && <p role="status" className="rounded-lg bg-emerald-50 p-3 text-sm text-emerald-700">{notice}</p>}
    {factory && <article className="rounded-xl border border-slate-200 bg-white p-5">
      <h3 className="font-semibold">Create factory dispatch</h3>
      <p className="mt-1 text-xs text-slate-500">Only QC-passed and packed pairs can be allocated. A pair can belong to one shipment only.</p>
      <div className="mt-3 grid gap-3 md:grid-cols-2">
        <label className="text-sm">Order<select value={orderId} onChange={e => setOrderId(e.target.value)} className={field}><option value="">Choose order</option>{availableOrders.map(o => <option key={o.id} value={o.id}>{o.order_number} · {o.status.replaceAll("_", " ")}</option>)}</select></label>
        <label className="text-sm">Carrier / logistics partner<input value={carrier} onChange={e => setCarrier(e.target.value)} placeholder="Carrier name" className={field}/></label>
        <label className="text-sm">Tracking number<input value={tracking} onChange={e => setTracking(e.target.value)} placeholder="Optional tracking number" className={field}/></label>
        <label className="text-sm">Dispatch reference / challan<input value={reference} onChange={e => setReference(e.target.value)} placeholder="Delivery challan reference" className={field}/></label>
      </div>
      <div className="mt-4"><div className="mb-2 flex justify-between gap-3"><h4 className="text-sm font-semibold">Packed pairs available for dispatch</h4><span className="text-xs text-slate-500">{selected.length} selected</span></div>
        <div className="max-h-56 space-y-2 overflow-y-auto rounded-lg border border-slate-100 p-3">
          {pairs.filter(p => p.status === "packed").map(p => <label key={p.id} className="flex items-center gap-3 text-sm"><input type="checkbox" checked={selected.includes(p.pair_code)} onChange={e => setSelected(v => e.target.checked ? [...v, p.pair_code] : v.filter(x => x !== p.pair_code))}/><span className="font-mono">{p.pair_code}</span><span className="text-xs text-slate-500">Size {p.size}</span></label>)}
          {orderId && !pairs.some(p => p.status === "packed") && <p className="py-3 text-sm text-slate-500">No packed pairs are available for this order.</p>}
          {!orderId && <p className="py-3 text-sm text-slate-500">Choose an order to load its pair records.</p>}
        </div>
      </div>
      <button disabled={busy || !orderId || !carrier.trim() || selected.length === 0} onClick={() => run(async () => {
        await call(`/shipments/orders/${orderId}`, "POST", { pair_codes: selected, carrier, tracking_number: tracking || null, dispatch_reference: reference || null });
        setSelected([]); setTracking(""); setReference(""); await refresh(); setNotice("Shipment created and selected pairs dispatched.");
      })} className="mt-4 rounded-lg bg-slate-900 px-4 py-2.5 text-sm font-semibold text-white disabled:opacity-40">Create shipment & dispatch pairs</button>
    </article>}

    <article className="rounded-xl border border-slate-200 bg-white p-5">
      <div className="flex items-center justify-between"><h3 className="font-semibold">Shipments</h3><button onClick={() => refresh().catch(e => setError(e.message))} className="text-sm font-medium text-blue-700">Refresh</button></div>
      <div className="mt-3 grid gap-3 lg:grid-cols-2">
        <div className="space-y-2">
          {shipments.map(s => <button key={s.id} onClick={() => setActiveShipment(s.id)} className={`w-full rounded-lg border p-3 text-left ${activeShipment === s.id ? "border-slate-900 bg-slate-50" : "border-slate-200"}`}>
            <div className="flex items-center justify-between gap-2"><b className="font-mono text-sm">{s.shipment_number}</b><span className="rounded-full bg-slate-100 px-2 py-1 text-xs capitalize">{s.status.replaceAll("_", " ")}</span></div>
            <p className="mt-1 text-sm">{s.order_number} · {s.carrier}</p>
            <p className="mt-1 text-xs text-slate-500">{s.pairs.length} pair(s){s.tracking_number ? ` · ${s.tracking_number}` : ""}</p>
          </button>)}
          {!shipments.length && <p className="py-8 text-center text-sm text-slate-500">No shipments have been created for this account.</p>}
        </div>
        <div className="rounded-lg bg-slate-50 p-4">
          {selectedShipment ? <>
            <div className="flex flex-wrap items-center justify-between gap-2"><h4 className="font-semibold">{selectedShipment.shipment_number}</h4><span className="text-xs capitalize text-slate-500">{selectedShipment.status.replaceAll("_", " ")}</span></div>
            <p className="mt-1 text-sm">{selectedShipment.order_number} · {selectedShipment.carrier}</p>
            {selectedShipment.tracking_number && <p className="mt-1 text-sm">Tracking: <b>{selectedShipment.tracking_number}</b></p>}
            {selectedShipment.dispatch_reference && <p className="text-sm">Dispatch reference: {selectedShipment.dispatch_reference}</p>}
            <p className="mt-3 text-xs font-semibold uppercase tracking-wide text-slate-500">Included pairs</p>
            <div className="mt-1 flex flex-wrap gap-2">{selectedShipment.pairs.map(p => <span key={p.pair_code} className="rounded-md border border-slate-200 bg-white px-2 py-1 font-mono text-xs">{p.pair_code} · {p.size}</span>)}</div>
            <p className="mt-4 text-xs font-semibold uppercase tracking-wide text-slate-500">Tracking history</p>
            <div className="mt-2 space-y-3">{selectedShipment.events.map(e => <div key={e.id} className="border-l-2 border-slate-300 pl-3"><p className="text-sm font-medium capitalize">{e.event_code.replaceAll("_", " ")}</p><p className="text-sm text-slate-600">{e.description}</p><p className="text-xs text-slate-400">{e.location ? `${e.location} · ` : ""}{new Date(e.occurred_at).toLocaleString()}</p></div>)}</div>
            {factory && selectedShipment.status !== "delivered" && <div className="mt-4 border-t border-slate-200 pt-4"><h5 className="text-sm font-semibold">Add tracking update</h5><div className="mt-2 grid gap-2 sm:grid-cols-2">
              <select value={eventCode} onChange={e => setEventCode(e.target.value)} className={field}><option value="picked_up">Picked up</option><option value="in_transit">In transit</option><option value="out_for_delivery">Out for delivery</option><option value="delivered">Delivered</option><option value="exception">Delivery exception</option></select>
              <input value={location} onChange={e => setLocation(e.target.value)} placeholder="Location (optional)" className={field}/>
              <input value={description} onChange={e => setDescription(e.target.value)} placeholder="Tracking note" className={`${field} sm:col-span-2`}/>
            </div><button disabled={busy || description.trim().length < 3} onClick={() => run(async () => {
              await call(`/shipments/${selectedShipment.id}/events`, "POST", { event_code: eventCode, description, location: location || null });
              setDescription(""); await refresh(); setNotice(eventCode === "delivered" ? "Delivery confirmed. Order completion was recalculated." : "Tracking update saved.");
            })} className="mt-2 rounded-lg bg-slate-900 px-3 py-2 text-xs font-semibold text-white disabled:opacity-40">Save tracking update</button></div>}
          </> : <p className="py-8 text-center text-sm text-slate-500">Select a shipment to inspect its pair allocation and delivery history.</p>}
        </div>
      </div>
    </article>
  </section>;
}
