"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";

type Product = { id: string; sku: string; name: string };
type Order = { id: string; order_number: string; status: string };
type Pair = { id: string; pair_code: string; size: string; status: string };
type Check = { id: string; code: string; label: string; instructions?: string | null; is_required: boolean };
type Defect = { id: string; defect_code: string; category: string; description: string; severity: string; status: string };
type Inspection = { id: string; outcome: string; inspected_at: string; notes?: string | null; defects: Defect[] };
type Metrics = { total_inspections: number; inspected_pairs: number; defect_count: number; open_defects: number; first_pass_yield_percent: number };
const API = process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000";
const field = "mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm";

export default function QualityPanel({ token, products, orders }: { token: string; products: Product[]; orders: Order[] }) {
  const [productId, setProductId] = useState("");
  const [orderId, setOrderId] = useState("");
  const [pairs, setPairs] = useState<Pair[]>([]);
  const [pairCode, setPairCode] = useState("");
  const [checklist, setChecklist] = useState<Check[]>([]);
  const [results, setResults] = useState<Record<string, string>>({});
  const [outcome, setOutcome] = useState("pass");
  const [notes, setNotes] = useState("");
  const [defectCode, setDefectCode] = useState("");
  const [category, setCategory] = useState("stitching");
  const [defectDescription, setDefectDescription] = useState("");
  const [severity, setSeverity] = useState("major");
  const [newCode, setNewCode] = useState("");
  const [newLabel, setNewLabel] = useState("");
  const [history, setHistory] = useState<Inspection[]>([]);
  const [metrics, setMetrics] = useState<Metrics | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  const call = useCallback(async (path: string, method = "GET", body?: unknown) => {
    const response = await fetch(`${API}/api/v1${path}`, {
      method, headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
      ...(body === undefined ? {} : { body: JSON.stringify(body) }),
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(data.detail || `Quality request failed (${response.status})`);
    return data;
  }, [token]);

  const refreshMetrics = useCallback(async () => setMetrics(await call("/quality/metrics")), [call]);
  const loadChecklist = useCallback(async () => {
    if (!productId) { setChecklist([]); return; }
    setChecklist(await call(`/quality/products/${productId}/checklist`));
  }, [call, productId]);

  useEffect(() => { refreshMetrics().catch(e => setError(e.message)); }, [refreshMetrics]);
  useEffect(() => { loadChecklist().catch(e => setError(e.message)); }, [loadChecklist]);
  useEffect(() => {
    if (!orderId) { setPairs([]); setPairCode(""); return; }
    call(`/production/orders/${orderId}/pairs`).then((rows: Pair[]) => {
      setPairs(rows); setPairCode(rows[0]?.pair_code || "");
    }).catch(e => setError(e.message));
  }, [orderId, call]);
  const refreshHistory = useCallback(async () => {
    if (!pairCode) { setHistory([]); return; }
    setHistory(await call(`/quality/pairs/${pairCode}/history`));
  }, [call, pairCode]);
  useEffect(() => { refreshHistory().catch(e => setError(e.message)); }, [refreshHistory]);

  async function run(action: () => Promise<void>) {
    setBusy(true); setError(""); setMessage("");
    try { await action(); }
    catch (e) { setError(e instanceof Error ? e.message : "Request failed"); }
    finally { setBusy(false); }
  }
  function submit(event: FormEvent, action: () => Promise<void>) { event.preventDefault(); void run(action); }

  return <section className="space-y-5">
    <div><h2 className="text-xl font-semibold">Quality control & defect management</h2><p className="mt-1 text-sm text-slate-500">Inspect each physical pair, record product-specific checks and defects, and preserve its QC history.</p></div>
    {error && <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>}
    {message && <p role="status" className="rounded-lg bg-emerald-50 p-3 text-sm text-emerald-700">{message}</p>}
    <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-5">
      {[["Inspections", metrics?.total_inspections ?? "—"], ["Pairs inspected", metrics?.inspected_pairs ?? "—"], ["Defects recorded", metrics?.defect_count ?? "—"], ["Open defects", metrics?.open_defects ?? "—"], ["First-pass yield", metrics ? `${metrics.first_pass_yield_percent}%` : "—"]].map(([label, value]) => <div key={label} className="rounded-xl border border-slate-200 bg-white p-4"><p className="text-xs text-slate-500">{label}</p><p className="mt-1 text-2xl font-semibold">{value}</p></div>)}
    </div>
    <div className="grid gap-4 xl:grid-cols-3">
      <article className="rounded-xl border border-slate-200 bg-white p-5 xl:col-span-1">
        <h3 className="font-semibold">Product QC checklist</h3>
        <label className="mt-3 block text-sm">Product<select value={productId} onChange={e => setProductId(e.target.value)} className={field}><option value="">Choose product</option>{products.map(p => <option key={p.id} value={p.id}>{p.sku} · {p.name}</option>)}</select></label>
        <div className="mt-3 space-y-2">{checklist.map(c => <div key={c.id} className="rounded-lg bg-slate-50 p-3 text-sm"><b>{c.code} · {c.label}</b><p className="text-xs text-slate-500">{c.is_required ? "Required" : "Optional"}{c.instructions ? ` · ${c.instructions}` : ""}</p></div>)}{productId && !checklist.length && <p className="text-sm text-slate-500">No checklist items configured yet.</p>}</div>
        <form onSubmit={e => submit(e, async () => { await call(`/quality/products/${productId}/checklist`, "POST", { code: newCode, label: newLabel, is_required: true }); setNewCode(""); setNewLabel(""); await loadChecklist(); setMessage("Checklist item added."); })} className="mt-4 space-y-2">
          <input required minLength={2} value={newCode} onChange={e => setNewCode(e.target.value)} placeholder="Check code e.g. STITCH-01" className={field}/>
          <input required minLength={2} value={newLabel} onChange={e => setNewLabel(e.target.value)} placeholder="Inspection requirement" className={field}/>
          <button disabled={busy || !productId} className="w-full rounded-lg bg-slate-900 px-3 py-2 text-sm font-semibold text-white disabled:opacity-40">Add required check</button>
        </form>
      </article>
      <article className="rounded-xl border border-slate-200 bg-white p-5 xl:col-span-2">
        <h3 className="font-semibold">Inspect a pair</h3>
        <div className="mt-3 grid gap-3 md:grid-cols-2">
          <label className="text-sm">Order<select value={orderId} onChange={e => setOrderId(e.target.value)} className={field}><option value="">Choose order</option>{orders.filter(o => ["approved", "in_production"].includes(o.status)).map(o => <option key={o.id} value={o.id}>{o.order_number}</option>)}</select></label>
          <label className="text-sm">Individual pair<select value={pairCode} onChange={e => setPairCode(e.target.value)} className={field}><option value="">Choose pair</option>{pairs.map(p => <option key={p.id} value={p.pair_code}>{p.pair_code} · size {p.size} · {p.status}</option>)}</select></label>
        </div>
        <p className="mt-3 text-xs text-slate-500">The selected pair must belong to a catalogue product with an applicable checklist. A failed or held inspection places it on quality hold.</p>
        <form onSubmit={e => submit(e, async () => {
          if (!pairCode) throw new Error("Choose an individual pair.");
          const defects = outcome === "pass" || !defectCode.trim() || !defectDescription.trim() ? [] : [{ defect_code: defectCode, category, description: defectDescription, severity }];
          if (outcome !== "pass" && !defects.length && !Object.values(results).includes("fail")) throw new Error("Record a failed check or defect for a failed/held inspection.");
          await call(`/quality/pairs/${pairCode}/inspections`, "POST", {
            outcome, notes, results: checklist.map(c => ({ checklist_item_id: c.id, result: results[c.id] || "na" })),
            defects,
          });
          setNotes(""); setDefectCode(""); setDefectDescription(""); setResults({});
          await refreshHistory(); await refreshMetrics(); setMessage("Inspection recorded; pair status updated.");
        })} className="mt-4 space-y-4">
          <div className="space-y-2">{checklist.map(c => <div key={c.id} className="flex flex-col gap-2 rounded-lg border border-slate-100 p-3 sm:flex-row sm:items-center sm:justify-between"><div><p className="text-sm font-medium">{c.label}{c.is_required ? " *" : ""}</p>{c.instructions && <p className="text-xs text-slate-500">{c.instructions}</p>}</div><select value={results[c.id] || (c.is_required ? "pass" : "na")} onChange={e => setResults(v => ({ ...v, [c.id]: e.target.value }))} className="rounded-lg border border-slate-300 px-3 py-2 text-sm"><option value="pass">Pass</option><option value="fail">Fail</option><option value="na">Not applicable</option></select></div>)}</div>
          <div className="grid gap-3 md:grid-cols-3">
            <label className="text-sm">Inspection outcome<select value={outcome} onChange={e => setOutcome(e.target.value)} className={field}><option value="pass">Pass</option><option value="fail">Fail</option><option value="hold">Hold</option></select></label>
            <label className="text-sm">Defect code<input value={defectCode} onChange={e => setDefectCode(e.target.value)} placeholder="e.g. STITCH-LOOSE" className={field}/></label>
            <label className="text-sm">Severity<select value={severity} onChange={e => setSeverity(e.target.value)} className={field}><option value="minor">Minor</option><option value="major">Major</option><option value="critical">Critical</option></select></label>
            <label className="text-sm">Defect category<select value={category} onChange={e => setCategory(e.target.value)} className={field}>{["stitching","leather","sole_bonding","sizing","finishing","hardware","packaging","other"].map(x => <option key={x} value={x}>{x.replaceAll("_", " ")}</option>)}</select></label>
            <label className="text-sm md:col-span-2">Defect description<input value={defectDescription} onChange={e => setDefectDescription(e.target.value)} placeholder="Describe the visible defect (optional for pass)" className={field}/></label>
          </div>
          <label className="block text-sm">Inspection notes<textarea value={notes} onChange={e => setNotes(e.target.value)} rows={2} className={field}/></label>
          <button disabled={busy || !pairCode} className="rounded-lg bg-slate-900 px-4 py-2.5 text-sm font-semibold text-white disabled:opacity-40">Save inspection</button>
        </form>
      </article>
    </div>
    <article className="rounded-xl border border-slate-200 bg-white p-5">
      <div className="flex items-center justify-between"><h3 className="font-semibold">Pair inspection history</h3><button onClick={() => refreshHistory().catch(e => setError(e.message))} className="text-sm font-medium text-blue-700">Refresh</button></div>
      <div className="mt-3 space-y-3">{history.map(h => <div key={h.id} className="rounded-lg border border-slate-100 p-4"><div className="flex flex-wrap items-center justify-between gap-2"><b className="capitalize">{h.outcome} inspection</b><span className="text-xs text-slate-500">{new Date(h.inspected_at).toLocaleString()}</span></div>{h.notes && <p className="mt-1 text-sm text-slate-600">{h.notes}</p>}{h.defects.map(d => <div key={d.id} className="mt-2 flex flex-wrap justify-between gap-2 rounded-lg bg-amber-50 p-3 text-sm"><span><b>{d.defect_code}</b> · {d.description}<span className="ml-2 text-xs capitalize">({d.severity} · {d.status})</span></span>{d.status === "open" && <button disabled={busy} onClick={() => run(async () => { await call(`/quality/defects/${d.id}/resolve`, "POST", { resolution_notes: "Corrective work completed; sent for reinspection." }); await refreshHistory(); await refreshMetrics(); setMessage("Defect marked resolved. Pair remains on hold until it passes reinspection."); })} className="text-xs font-semibold text-blue-700">Mark rework complete</button>}</div>)}</div>)}{!history.length && <p className="py-6 text-center text-sm text-slate-500">Select a pair to view its inspection history.</p>}</div>
    </article>
  </section>;
}
