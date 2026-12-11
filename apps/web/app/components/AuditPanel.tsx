"use client";

import { useCallback, useEffect, useState } from "react";

type AuditItem = {
  id: string; action: string; entity_type: string; entity_id: string;
  actor_id: string | null; order_id: string | null; pair_id: string | null;
  before: Record<string, unknown> | null; after: Record<string, unknown> | null;
  request_id: string | null; occurred_at: string;
};
const API = process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000";
const field = "rounded-lg border border-slate-300 px-3 py-2 text-sm";

export default function AuditPanel({ token, role }: { token: string; role: string }) {
  const [items, setItems] = useState<AuditItem[]>([]);
  const [action, setAction] = useState("");
  const [pairId, setPairId] = useState("");
  const [orderId, setOrderId] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const query = useCallback(() => {
    const params = new URLSearchParams();
    if (action.trim()) params.set("action", action.trim());
    if (pairId.trim()) params.set("pair_id", pairId.trim());
    if (orderId.trim()) params.set("order_id", orderId.trim());
    params.set("limit", "100");
    return params.toString();
  }, [action, pairId, orderId]);

  const load = useCallback(async () => {
    setLoading(true); setError("");
    try {
      const response = await fetch(`${API}/api/v1/audit/events?${query()}`, {
        headers: { Authorization: `Bearer ${token}` },
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.detail || "Audit records could not be loaded");
      setItems(data.items || []);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Audit records could not be loaded");
    } finally { setLoading(false); }
  }, [query, token]);

  useEffect(() => { void load(); }, [load]);

  async function exportCsv() {
    try {
      const response = await fetch(`${API}/api/v1/audit/events/export.csv?${query()}`, {
        headers: { Authorization: `Bearer ${token}` },
      });
      if (!response.ok) {
        const data = await response.json().catch(() => ({}));
        throw new Error(data.detail || "Audit export failed");
      }
      const blob = await response.blob();
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url; link.download = "footflow-audit-events.csv"; link.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Audit export failed");
    }
  }

  return <section className="space-y-4 rounded-xl border border-slate-200 bg-white p-5">
    <div className="flex flex-wrap items-center justify-between gap-3">
      <div><h2 className="font-semibold">Audit & compliance history</h2><p className="mt-1 text-sm text-slate-500">Append-only records of selected order, production, quality and dispatch actions.</p></div>
      <div className="flex gap-2"><button onClick={() => void load()} disabled={loading} className="rounded-lg border border-slate-300 px-3 py-2 text-sm">{loading ? "Loading…" : "Refresh"}</button>{role === "admin" && <button onClick={() => void exportCsv()} className="rounded-lg bg-slate-900 px-3 py-2 text-sm text-white">Export CSV</button>}</div>
    </div>
    <div className="grid gap-2 md:grid-cols-3">
      <input className={field} placeholder="Action (e.g. quality.defect.resolved)" value={action} onChange={(event) => setAction(event.target.value)} />
      <input className={field} placeholder="Pair ID" value={pairId} onChange={(event) => setPairId(event.target.value)} />
      <input className={field} placeholder="Order ID" value={orderId} onChange={(event) => setOrderId(event.target.value)} />
    </div>
    <div className="flex gap-2"><button onClick={() => void load()} className="rounded-lg bg-blue-700 px-3 py-2 text-sm text-white">Apply filters</button><button onClick={() => { setAction(""); setPairId(""); setOrderId(""); }} className="rounded-lg border border-slate-300 px-3 py-2 text-sm">Clear</button></div>
    {error && <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>}
    <div className="space-y-2">
      {items.map((item) => <article key={item.id} className="rounded-lg border border-slate-200 p-3">
        <div className="flex flex-wrap items-center justify-between gap-2"><p className="text-sm font-semibold">{item.action}</p><time className="text-xs text-slate-500">{new Date(item.occurred_at).toLocaleString()}</time></div>
        <p className="mt-1 text-xs text-slate-500">{item.entity_type} · {item.entity_id}{item.actor_id ? ` · Actor ${item.actor_id}` : " · Actor unavailable"}</p>
        {(item.order_id || item.pair_id || item.request_id) && <p className="mt-1 break-all text-xs text-slate-500">{[item.order_id && `Order ${item.order_id}`, item.pair_id && `Pair ${item.pair_id}`, item.request_id && `Request ${item.request_id}`].filter(Boolean).join(" · ")}</p>}
        {(item.before || item.after) && <details className="mt-2 text-xs"><summary className="cursor-pointer text-blue-700">View change details</summary><div className="mt-2 grid gap-2 md:grid-cols-2"><pre className="overflow-auto rounded bg-slate-50 p-2">Before: {JSON.stringify(item.before, null, 2)}</pre><pre className="overflow-auto rounded bg-slate-50 p-2">After: {JSON.stringify(item.after, null, 2)}</pre></div></details>}
      </article>)}
      {!loading && items.length === 0 && <p className="rounded-lg bg-slate-50 p-4 text-sm text-slate-500">No audit records match these filters.</p>}
    </div>
    <p className="text-xs text-slate-400">Showing the latest 100 matching records. CSV export is restricted to administrators and capped at 10,000 records per export.</p>
  </section>;
}
