"use client";

import { FormEvent, useCallback, useEffect, useMemo, useState } from "react";

type User = { id: string; email: string; full_name: string; role: "admin" | "buyer" | "factory_staff" };
type Product = { id: string; sku: string; name: string; category: string; description?: string | null; is_custom: boolean };
type OrderItem = { id: string; description: string; quantity_pairs: number; size_breakdown: Record<string, number>; colour?: string | null };
type Order = { id: string; order_number: string; buyer_id: string; status: string; requested_delivery_date?: string | null; committed_delivery_date?: string | null; created_at: string; items: OrderItem[] };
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
  const [tab, setTab] = useState<"overview" | "orders" | "catalogue">("overview");
  const [loading, setLoading] = useState(false);
  const [notice, setNotice] = useState<Notice | null>(null);
  const [description, setDescription] = useState("");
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
        items: [{ description, quantity_pairs: Number(quantity), size_breakdown: sizeBreakdown }],
      }) });
      setNotice({ kind: "success", text: "Order submitted to the factory for review." });
      setDescription(""); await refresh(); setTab("orders");
    } catch (error) { setNotice({ kind: "error", text: error instanceof Error ? error.message : "Could not submit order" }); }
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
          {(["overview", "orders", "catalogue"] as const).map((item) => <button key={item} onClick={() => setTab(item)} className={`border-b-2 px-4 py-3 text-sm font-medium capitalize ${tab === item ? "border-slate-900 text-slate-900" : "border-transparent text-slate-500"}`}>{item}</button>)}
        </nav>
        {tab === "overview" && <>
          <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            {[["Orders", metrics.total], ["Awaiting review", metrics.pending], ["In production", metrics.production], ["Pairs ordered", metrics.pairs]].map(([label, value]) => <article key={label} className="rounded-xl border border-slate-200 bg-white p-5"><p className="text-sm text-slate-500">{label}</p><p className="mt-3 text-3xl font-semibold">{value}</p><p className="mt-2 text-xs text-slate-400">Live API records</p></article>)}
          </section>
          <section className="rounded-xl border border-slate-200 bg-white p-6"><div className="flex items-center justify-between"><h2 className="font-semibold">Recent orders</h2><button onClick={() => setTab("orders")} className="text-sm font-medium text-blue-700">View all →</button></div><OrderTable orders={orders.slice(0, 5)} /></section>
          {user.role === "buyer" && <OrderForm description={description} setDescription={setDescription} quantity={quantity} setQuantity={setQuantity} sizes={sizes} setSizes={setSizes} requestedDate={requestedDate} setRequestedDate={setRequestedDate} submitOrder={submitOrder} loading={loading} />}
        </>}
        {tab === "orders" && <section className="rounded-xl border border-slate-200 bg-white p-6"><h2 className="font-semibold">Order management</h2><p className="mt-1 text-sm text-slate-500">Orders visible to your account.</p><OrderTable orders={orders} /><div className="mt-4 space-y-2">{user.role !== "buyer" && orders.filter((o) => ["submitted", "under_review"].includes(o.status)).map((order) => <div key={order.id} className="flex flex-wrap items-center justify-between gap-3 rounded-lg bg-slate-50 p-3"><span className="text-sm font-medium">{order.order_number} · {order.items.reduce((n, i) => n + i.quantity_pairs, 0)} pairs</span><div className="flex gap-2"><button onClick={() => review(order, "approved")} disabled={loading} className="rounded-md bg-emerald-700 px-3 py-2 text-xs font-semibold text-white">Approve</button><button onClick={() => review(order, "rejected")} disabled={loading} className="rounded-md border border-red-200 px-3 py-2 text-xs font-semibold text-red-700">Reject</button></div></div>)}</div></section>}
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

function OrderForm({ description, setDescription, quantity, setQuantity, sizes, setSizes, requestedDate, setRequestedDate, submitOrder, loading }: {
  description: string; setDescription: (v: string) => void; quantity: string; setQuantity: (v: string) => void;
  sizes: string; setSizes: (v: string) => void; requestedDate: string; setRequestedDate: (v: string) => void;
  submitOrder: (event: FormEvent<HTMLFormElement>) => void; loading: boolean;
}) {
  return <section className="rounded-xl border border-slate-200 bg-white p-6"><h2 className="font-semibold">Place a new order</h2><p className="mt-1 text-sm text-slate-500">Submit a footwear requirement for factory review.</p><form onSubmit={submitOrder} className="mt-5 grid gap-4 md:grid-cols-2"><label className="text-sm font-medium md:col-span-2">Product / custom specification<input required minLength={2} value={description} onChange={(e) => setDescription(e.target.value)} placeholder="e.g. Men's formal leather shoe, black" className="mt-1.5 w-full rounded-lg border border-slate-300 px-3 py-2.5 font-normal" /></label><label className="text-sm font-medium">Total pairs<input required type="number" min="1" value={quantity} onChange={(e) => setQuantity(e.target.value)} className="mt-1.5 w-full rounded-lg border border-slate-300 px-3 py-2.5 font-normal" /></label><label className="text-sm font-medium">Requested delivery date<input type="date" value={requestedDate} onChange={(e) => setRequestedDate(e.target.value)} className="mt-1.5 w-full rounded-lg border border-slate-300 px-3 py-2.5 font-normal" /></label><label className="text-sm font-medium md:col-span-2">Size breakdown <span className="font-normal text-slate-400">(format: size:quantity, comma separated)</span><input required value={sizes} onChange={(e) => setSizes(e.target.value)} className="mt-1.5 w-full rounded-lg border border-slate-300 px-3 py-2.5 font-normal" /></label><div className="md:col-span-2"><button disabled={loading} className="rounded-lg bg-slate-900 px-5 py-3 text-sm font-semibold text-white disabled:opacity-50">Submit order for review</button></div></form></section>;
}
