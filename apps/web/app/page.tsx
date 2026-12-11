const metrics = [
  { label: "Active orders", value: "24", note: "+4 this week" },
  { label: "Pairs in production", value: "3,840", note: "Across all stages" },
  { label: "Awaiting approval", value: "7", note: "Buyer submissions" },
  { label: "Dispatch due", value: "5", note: "Next 7 days" },
];

const stages = [
  ["Material preparation", 92], ["Cutting", 78], ["Skiving", 64],
  ["Stitching", 51], ["Lasting", 38], ["Sole attaching", 27],
  ["Finishing & QC", 16], ["Packing", 9],
] as const;

export default function Home() {
  return (
    <main className="min-h-screen">
      <header className="flex flex-wrap items-center justify-between gap-4 border-b bg-white px-6 py-4">
        <div>
          <div className="text-xl font-bold tracking-tight">FOOTFLOW</div>
          <div className="text-xs text-slate-500">Manufacturing operations</div>
        </div>
        <div className="text-sm text-slate-600">Single Factory · Management View</div>
      </header>

      <div className="mx-auto max-w-7xl space-y-6 px-5 py-8">
        <section className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <p className="text-sm text-slate-500">MANAGEMENT OVERVIEW</p>
            <h1 className="mt-1 text-3xl font-semibold">Factory dashboard</h1>
            <p className="mt-2 text-sm text-slate-500">A unified view of orders, production and delivery.</p>
          </div>
          <span className="rounded-full bg-amber-50 px-3 py-1.5 text-xs font-medium text-amber-800">Demo data · Not live factory data</span>
        </section>

        <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {metrics.map((metric) => (
            <article key={metric.label} className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <p className="text-sm text-slate-500">{metric.label}</p>
              <p className="mt-3 text-3xl font-semibold">{metric.value}</p>
              <p className="mt-2 text-xs text-slate-400">{metric.note}</p>
            </article>
          ))}
        </section>

        <section className="grid gap-5 lg:grid-cols-[1.4fr_1fr]">
          <article className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="font-semibold">Production by stage</h2>
            <p className="mb-5 mt-1 text-sm text-slate-500">Illustrative workload distribution</p>
            <div className="space-y-4">
              {stages.map(([stage, value]) => (
                <div key={stage}>
                  <div className="mb-1.5 flex justify-between text-sm">
                    <span>{stage}</span><span className="text-slate-500">{value}%</span>
                  </div>
                  <div className="h-2 overflow-hidden rounded-full bg-slate-100">
                    <div className="h-full rounded-full bg-blue-600" style={{ width: `${value}%` }} />
                  </div>
                </div>
              ))}
            </div>
          </article>

          <article className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="font-semibold">Recent orders</h2>
            <p className="mb-5 mt-1 text-sm text-slate-500">Example order records</p>
            <div className="space-y-4">
              {[
                ["FF-2026-001", "ABC Footwear Traders", "500 pairs", "In production"],
                ["FF-2026-002", "Metro Shoe House", "240 pairs", "Under review"],
                ["FF-2026-003", "Urban Leather Co.", "120 pairs", "Approved"],
              ].map(([id, buyer, qty, status]) => (
                <div key={id} className="border-b border-slate-100 pb-4 last:border-0">
                  <div className="flex justify-between gap-2">
                    <span className="text-sm font-semibold">{id}</span>
                    <span className="text-xs text-blue-700">{status}</span>
                  </div>
                  <p className="mt-1 text-sm text-slate-600">{buyer}</p>
                  <p className="mt-1 text-xs text-slate-400">{qty}</p>
                </div>
              ))}
            </div>
          </article>
        </section>

        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="font-semibold">Phase 1 foundation</h2>
          <p className="mt-2 text-sm leading-6 text-slate-600">
            This starter establishes the application shell and initial backend domain model.
            Authentication, buyer access controls, migrations and live order workflows are the next build steps.
            Dashboard figures above are sample data, not operational records.
          </p>
        </section>
      </div>
    </main>
  );
}
