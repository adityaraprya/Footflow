"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";

type Order = { id: string; order_number: string; status: string };
type Workstation = { id: string; code: string; name: string; department: string; parallel_capacity: number };
type Operator = { id: string; employee_code: string; full_name: string; skill_department: string };
type Shift = { id: string; name: string; weekday: number; start_time: string; end_time: string };
type Plan = { id: string; order_item_id: string; estimated_labor_minutes: number; status: string };
type Schedule = { id: string; production_plan_id: string; workstation_id: string; operator_id?: string | null; stage_code: string; starts_at: string; ends_at: string; status: string };
const API = process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000";
const inputClass = "mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm";

export default function SchedulingPanel({ token, orders }: { token: string; orders: Order[] }) {
  const [workstations, setWorkstations] = useState<Workstation[]>([]);
  const [factoryTimezone, setFactoryTimezone] = useState("Asia/Kolkata");
  const [operators, setOperators] = useState<Operator[]>([]);
  const [shifts, setShifts] = useState<Shift[]>([]);
  const [schedule, setSchedule] = useState<Schedule[]>([]);
  const [plans, setPlans] = useState<Plan[]>([]);
  const [orderId, setOrderId] = useState("");
  const [workstationId, setWorkstationId] = useState("");
  const [operatorId, setOperatorId] = useState("");
  const [planId, setPlanId] = useState("");
  const [stageCode, setStageCode] = useState("cutting");
  const [startsAt, setStartsAt] = useState("");
  const [endsAt, setEndsAt] = useState("");
  const [wsCode, setWsCode] = useState("");
  const [wsName, setWsName] = useState("");
  const [department, setDepartment] = useState("cutting");
  const [capacity, setCapacity] = useState("1");
  const [employeeCode, setEmployeeCode] = useState("");
  const [operatorName, setOperatorName] = useState("");
  const [skill, setSkill] = useState("cutting");
  const [shiftName, setShiftName] = useState("Day");
  const [weekday, setWeekday] = useState("0");
  const [shiftStart, setShiftStart] = useState("09:00");
  const [shiftEnd, setShiftEnd] = useState("17:00");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  const call = useCallback(async (path: string, method = "GET", body?: unknown) => {
    const response = await fetch(`${API}/api/v1${path}`, {
      method, headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
      ...(body === undefined ? {} : { body: JSON.stringify(body) }),
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(data.detail || `Scheduling request failed (${response.status})`);
    return data;
  }, [token]);

  const refresh = useCallback(async () => {
    const [tz, ws, ops, sh, rows] = await Promise.all([
      call("/scheduling/timezone"), call("/scheduling/workstations"), call("/scheduling/operators"),
      call("/scheduling/shifts"), call("/scheduling/schedule"),
    ]);
    setFactoryTimezone(tz.timezone); setWorkstations(ws); setOperators(ops); setShifts(sh); setSchedule(rows);
    if (!workstationId && ws.length) setWorkstationId(ws[0].id);
  }, [call, workstationId]);

  useEffect(() => { refresh().catch(e => setError(e.message)); }, [refresh]);
  useEffect(() => {
    if (!orderId) { setPlans([]); setPlanId(""); return; }
    call(`/planning/orders/${orderId}/plans`).then((rows: Plan[]) => {
      setPlans(rows); setPlanId(rows[0]?.id || "");
    }).catch(e => setError(e.message));
  }, [orderId, call]);

  async function run(action: () => Promise<void>) {
    setBusy(true); setError(""); setMessage("");
    try { await action(); }
    catch (e) { setError(e instanceof Error ? e.message : "Request failed"); }
    finally { setBusy(false); }
  }

  function submit(event: FormEvent, action: () => Promise<void>) {
    event.preventDefault();
    void run(action);
  }

  const weekdays = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];
  const workstation = workstations.find(w => w.id === workstationId);
  const operator = operators.find(o => o.id === operatorId);

  return <section className="space-y-5">
    <div><h2 className="text-xl font-semibold">Factory scheduling</h2><p className="mt-1 text-sm text-slate-500">Register resources and shifts, then reserve workstation and operator time against an approved production plan.</p></div>
    {error && <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>}
    {message && <p role="status" className="rounded-lg bg-emerald-50 p-3 text-sm text-emerald-700">{message}</p>}
    <div className="grid gap-4 xl:grid-cols-3">
      <article className="rounded-xl border border-slate-200 bg-white p-5">
        <h3 className="font-semibold">Workstations</h3><p className="mt-1 text-xs text-slate-500">Parallel capacity is the maximum simultaneous bookings.</p>
        <div className="mt-3 space-y-2">{workstations.map(w => <div key={w.id} className="rounded-lg bg-slate-50 p-3 text-sm"><b>{w.code} · {w.name}</b><p className="text-xs text-slate-500">{w.department} · capacity {w.parallel_capacity}</p></div>)}</div>
        <form onSubmit={e => submit(e, async () => { await call("/scheduling/workstations", "POST", { code: wsCode, name: wsName, department, parallel_capacity: Number(capacity) }); setWsCode(""); setWsName(""); await refresh(); setMessage("Workstation created."); })} className="mt-4 space-y-2">
          <input required value={wsCode} onChange={e => setWsCode(e.target.value)} placeholder="Code e.g. CUT-01" className={inputClass}/>
          <input required value={wsName} onChange={e => setWsName(e.target.value)} placeholder="Workstation name" className={inputClass}/>
          <input required value={department} onChange={e => setDepartment(e.target.value)} placeholder="Department" className={inputClass}/>
          <label className="block text-xs">Parallel capacity<input type="number" min="1" max="50" value={capacity} onChange={e => setCapacity(e.target.value)} className={inputClass}/></label>
          <button disabled={busy} className="w-full rounded-lg bg-slate-900 px-3 py-2 text-sm font-semibold text-white">Add workstation</button>
        </form>
      </article>
      <article className="rounded-xl border border-slate-200 bg-white p-5">
        <h3 className="font-semibold">Factory operators</h3>
        <div className="mt-3 space-y-2">{operators.map(o => <div key={o.id} className="rounded-lg bg-slate-50 p-3 text-sm"><b>{o.employee_code} · {o.full_name}</b><p className="text-xs text-slate-500">Skill: {o.skill_department}</p></div>)}</div>
        <form onSubmit={e => submit(e, async () => { await call("/scheduling/operators", "POST", { employee_code: employeeCode, full_name: operatorName, skill_department: skill }); setEmployeeCode(""); setOperatorName(""); await refresh(); setMessage("Operator created."); })} className="mt-4 space-y-2">
          <input required value={employeeCode} onChange={e => setEmployeeCode(e.target.value)} placeholder="Employee code" className={inputClass}/>
          <input required value={operatorName} onChange={e => setOperatorName(e.target.value)} placeholder="Full name" className={inputClass}/>
          <input required value={skill} onChange={e => setSkill(e.target.value)} placeholder="Skill department" className={inputClass}/>
          <button disabled={busy} className="w-full rounded-lg bg-slate-900 px-3 py-2 text-sm font-semibold text-white">Add operator</button>
        </form>
      </article>
      <article className="rounded-xl border border-slate-200 bg-white p-5">
        <h3 className="font-semibold">Weekly shifts</h3>
        <div className="mt-3 space-y-2">{shifts.map(s => <div key={s.id} className="rounded-lg bg-slate-50 p-3 text-sm"><b>{weekdays[s.weekday]} · {s.name}</b><p className="text-xs text-slate-500">{s.start_time}–{s.end_time}</p></div>)}</div>
        <form onSubmit={e => submit(e, async () => { await call("/scheduling/shifts", "POST", { name: shiftName, weekday: Number(weekday), start_time: shiftStart, end_time: shiftEnd }); await refresh(); setMessage("Shift added."); })} className="mt-4 space-y-2">
          <input required value={shiftName} onChange={e => setShiftName(e.target.value)} placeholder="Shift name" className={inputClass}/>
          <select value={weekday} onChange={e => setWeekday(e.target.value)} className={inputClass}>{weekdays.map((d, i) => <option key={d} value={i}>{d}</option>)}</select>
          <div className="grid grid-cols-2 gap-2"><label className="text-xs">Start<input type="time" value={shiftStart} onChange={e => setShiftStart(e.target.value)} className={inputClass}/></label><label className="text-xs">End<input type="time" value={shiftEnd} onChange={e => setShiftEnd(e.target.value)} className={inputClass}/></label></div>
          <button disabled={busy} className="w-full rounded-lg bg-slate-900 px-3 py-2 text-sm font-semibold text-white">Add weekly shift</button>
        </form>
      </article>
    </div>
    <article className="rounded-xl border border-slate-200 bg-white p-5">
      <h3 className="font-semibold">Allocate production time</h3>
      <form onSubmit={e => submit(e, async () => {
        if (!planId || !workstationId) throw new Error("Choose a production plan and workstation.");
        await call("/scheduling/schedule", "POST", { production_plan_id: planId, workstation_id: workstationId, operator_id: operatorId || null, stage_code: stageCode, starts_at: startsAt, ends_at: endsAt });
        await refresh(); setMessage("Schedule allocation created.");
      })} className="mt-4 grid gap-3 md:grid-cols-2 xl:grid-cols-3">
        <label className="text-sm">Approved / in-production order<select required value={orderId} onChange={e => setOrderId(e.target.value)} className={inputClass}><option value="">Choose order</option>{orders.filter(o => ["approved", "in_production"].includes(o.status)).map(o => <option key={o.id} value={o.id}>{o.order_number}</option>)}</select></label>
        <label className="text-sm">Production plan<select required value={planId} onChange={e => setPlanId(e.target.value)} className={inputClass}><option value="">Choose plan</option>{plans.map(p => <option key={p.id} value={p.id}>{p.id.slice(0, 8)} · {p.estimated_labor_minutes} labour min</option>)}</select></label>
        <label className="text-sm">Workstation<select required value={workstationId} onChange={e => setWorkstationId(e.target.value)} className={inputClass}><option value="">Choose workstation</option>{workstations.map(w => <option key={w.id} value={w.id}>{w.code} · {w.name}</option>)}</select></label>
        <label className="text-sm">Operator (optional)<select value={operatorId} onChange={e => setOperatorId(e.target.value)} className={inputClass}><option value="">Unassigned</option>{operators.filter(o => !workstation || o.skill_department.toLowerCase() === workstation.department.toLowerCase()).map(o => <option key={o.id} value={o.id}>{o.employee_code} · {o.full_name}</option>)}</select>{operator && <span className="text-xs text-slate-400">Skill: {operator.skill_department}</span>}</label>
        <label className="text-sm">Routing stage code<input required value={stageCode} onChange={e => setStageCode(e.target.value)} className={inputClass} placeholder="e.g. cutting"/></label>
        <div className="grid grid-cols-2 gap-2"><label className="text-sm">Start<input required type="datetime-local" value={startsAt} onChange={e => setStartsAt(e.target.value)} className={inputClass}/></label><label className="text-sm">End<input required type="datetime-local" value={endsAt} onChange={e => setEndsAt(e.target.value)} className={inputClass}/></label></div>
        <div className="md:col-span-2 xl:col-span-3"><button disabled={busy || !plans.length || !workstations.length} className="rounded-lg bg-slate-900 px-4 py-2.5 text-sm font-semibold text-white disabled:opacity-40">Check constraints & allocate</button></div>
      </form>
      <p className="mt-3 text-xs text-slate-500">Enter times in the factory timezone configured on the API. Each allocation must fit a configured shift. Workstation overlap is checked against parallel capacity; operator overlap is prohibited. Blocks cannot cross midnight.</p>
    </article>
    <article className="rounded-xl border border-slate-200 bg-white p-5">
      <div className="flex items-center justify-between gap-3"><h3 className="font-semibold">Scheduled work</h3><button onClick={() => refresh().catch(e => setError(e.message))} className="text-sm font-medium text-blue-700">Refresh</button></div>
      <div className="mt-3 overflow-x-auto"><table className="w-full min-w-[720px] text-left text-sm"><thead className="text-xs text-slate-500"><tr><th className="py-2">Stage</th><th>Workstation</th><th>Operator</th><th>Start</th><th>End</th><th>Status</th></tr></thead><tbody>{schedule.map(s => <tr key={s.id} className="border-t border-slate-100"><td className="py-3">{s.stage_code}</td><td>{workstations.find(w => w.id === s.workstation_id)?.code || s.workstation_id.slice(0, 8)}</td><td>{operators.find(o => o.id === s.operator_id)?.full_name || "Unassigned"}</td><td>{new Date(s.starts_at).toLocaleString(undefined, { timeZone: factoryTimezone })}</td><td>{new Date(s.ends_at).toLocaleString(undefined, { timeZone: factoryTimezone })}</td><td className="capitalize">{s.status}</td></tr>)}</tbody></table>{!schedule.length && <p className="py-5 text-center text-sm text-slate-500">No schedule allocations yet.</p>}</div>
    </article>
  </section>;
}
