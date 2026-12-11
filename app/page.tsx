import config from "@/radar.config.json";
import { CATEGORIES, RINGS, getRadar, type Category, type Radar } from "@/lib/radar";
import { Signals } from "./signals";

const card = "rounded-2xl border border-ice bg-white shadow-card";
const label = "text-[13px] font-bold";
const TOPIC_TAG = ["bg-yellow", "bg-pink", "bg-green", "bg-cream"];

export default async function Page() {
  const radar = await getRadar();
  const { kpis } = radar;

  return (
    <>
      <div className={`mx-auto flex max-w-[1440px] items-center justify-between px-2 pb-3 text-white ${label}`}>
        <span>{radar.live ? "Live from the Parallel Monitor API" : "Snapshot data. Set PARALLEL_API_KEY for live."}</span>
        <span className="flex items-center gap-5">
          <span className="flex items-center gap-2">
            <span className={`inline-block size-2.5 rounded-full ${radar.live ? "bg-green" : "bg-yellow"}`} />
            Updated {radar.updated}
          </span>
          <a href={config.repo} className="underline underline-offset-4 hover:opacity-80">
            GitHub
          </a>
        </span>
      </div>

      <main className="mx-auto max-w-[1440px] overflow-hidden rounded-2xl bg-white shadow-xl">
        <header className="mx-auto flex max-w-7xl items-center justify-between px-6 py-4">
          <a href="#" className="text-[22px] font-extrabold tracking-tight text-blue [font-stretch:120%]">
            Relewise Radar
          </a>
          <nav className={`hidden items-center gap-8 text-[15px] font-bold text-muted md:flex`}>
            {["Overview", "Competitors", "Market", "Signals", "Monitors"].map((s) => (
              <a key={s} href={`#${s.toLowerCase()}`} className="transition-colors hover:text-blue">
                {s}
              </a>
            ))}
          </nav>
          <a
            href={`${config.repo}#readme`}
            className="hidden h-[45px] items-center rounded-full border-2 border-blue px-6 text-[15px] font-bold whitespace-nowrap text-blue transition-colors hover:bg-ice-light sm:inline-flex"
          >
            How it works
          </a>
        </header>

        <section id="overview" className="mx-auto max-w-7xl px-6 pb-12 pt-14 text-center">
          <h1 className="mb-4 text-4xl sm:text-5xl">
            What moved<span className="text-blue">.</span> This month<span className="text-pink">.</span>
          </h1>
          <p className="mx-auto mb-12 max-w-2xl text-lg text-muted">
            {kpis.monitors} monitors watch competitors and the market every day. Every signal links to its source.
          </p>
          <dl className="grid grid-cols-2 gap-4 text-left sm:gap-6 lg:grid-cols-4">
            <Kpi name="Active monitors" value={kpis.monitors} />
            <Kpi name="Signals, last 30 days" value={kpis.signals30} />
            <Kpi name="Competitors with news" value={kpis.withNews} of={kpis.competitors} />
            <Kpi name="Last check" value={kpis.lastCheck} />
          </dl>
        </section>

        <section id="competitors" className="mx-auto max-w-7xl px-3 py-8 sm:px-6">
          <div className="grid items-center gap-10 rounded-[3rem] bg-ice p-6 lg:grid-cols-12 lg:p-12">
            <div className="lg:col-span-7">
              <RadarChart blips={radar.blips} />
              <p className="mt-2 text-center text-[13px] text-muted">
                One dot per competitor, placed by its latest signal. Newest in the middle: this week, this month, this quarter.
              </p>
            </div>
            <div className={`${card} p-7 lg:col-span-5`}>
              <h2 className="mb-6 text-[22px]">Most active competitors</h2>
              <ol className="divide-y divide-ice-dark">
                {radar.mostActive.map((c) => (
                  <li key={c.key} className="flex items-center justify-between gap-4 py-3.5 first:pt-0 last:pb-0">
                    <div className="w-32">
                      <div className="text-[15px] font-bold">{c.name}</div>
                      <div className="text-[13px] text-muted">{c.latest?.when ?? "No news"}</div>
                    </div>
                    <div className="h-2 flex-1 overflow-hidden rounded-full bg-ice">
                      <div
                        className="h-full rounded-full bg-blue"
                        style={{ width: `${(100 * c.count) / Math.max(1, radar.mostActive[0].count)}%` }}
                      />
                    </div>
                    <div className="w-8 text-right text-[15px] font-bold tabular-nums">{c.count}</div>
                  </li>
                ))}
              </ol>
              <p className="mt-5 text-[13px] text-muted">Signals in the last {RINGS[2]} days.</p>
            </div>
          </div>
        </section>

        <section id="market" className="mx-auto max-w-7xl px-6 py-12">
          <h2 className="mb-8 text-4xl">
            Market<span className="text-blue">.</span>
          </h2>
          <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
            {radar.topics.map((t, i) => (
              <article key={t.key} className={`${card} flex flex-col justify-between p-6`}>
                <div>
                  <div className="mb-4 flex items-center justify-between">
                    <span className={`rounded-full px-3 py-1 ${label} ${TOPIC_TAG[i % TOPIC_TAG.length]}`}>{t.name}</span>
                    <span className="text-[22px] font-bold tabular-nums">{t.count}</span>
                  </div>
                  <p>{t.latest?.headline ?? "No signals yet."}</p>
                </div>
                {t.latest && (
                  <div className="mt-4 border-t border-ice-dark pt-3 text-[13px] text-muted">
                    {t.latest.when}
                    {t.latest.url && (
                      <>
                        {" · "}
                        <a href={t.latest.url} target="_blank" rel="noopener noreferrer" className="font-bold text-blue hover:underline">
                          {t.latest.domain}
                        </a>
                      </>
                    )}
                  </div>
                )}
              </article>
            ))}
          </div>
        </section>

        <section id="signals" className="mx-auto max-w-7xl px-6 py-12">
          <Signals signals={radar.signals} />
        </section>

        <section id="monitors" className="mx-auto max-w-7xl px-6 py-12">
          <h2 className="mb-8 text-4xl">
            Monitors<span className="text-green">.</span>
          </h2>
          <div className={`${card} overflow-x-auto`}>
            <table className="w-full min-w-[720px] text-left">
              <thead>
                <tr className={`border-b border-ice-dark bg-ice-light text-muted ${label}`}>
                  {["Monitor", "Watches", "Frequency", "Processor", "Last run", "Status"].map((h) => (
                    <th key={h} className="px-6 py-3.5 last:text-right">
                      {h}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-ice-dark">
                {radar.monitors.map((m) => (
                  <tr key={m.id}>
                    <td className="px-6 py-4 text-[15px] font-bold whitespace-nowrap">{m.name}</td>
                    <td className="max-w-md truncate px-6 py-4 text-muted" title={m.query}>
                      {m.query}
                    </td>
                    <td className="px-6 py-4">{m.frequency}</td>
                    <td className="px-6 py-4 text-muted">{m.processor}</td>
                    <td className="px-6 py-4 whitespace-nowrap tabular-nums">{m.lastRun}</td>
                    <td className="px-6 py-4 text-right">
                      <span className={`rounded-full bg-green-light px-3 py-1 text-green-dark ${label}`}>active</span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        <footer className="mt-8 bg-cream-light">
          <p className="mx-auto max-w-7xl px-6 py-6 text-muted">
            Unofficial demo. Not operated by Relewise. Data: Parallel Monitor API. Signals are
            machine-collected; follow the source link before acting on one.
          </p>
        </footer>
      </main>
    </>
  );
}

function Kpi({ name, value, of }: { name: string; value: string | number; of?: number }) {
  return (
    <div className={`${card} p-6`}>
      <dt className={`mb-2 text-muted ${label}`}>{name}</dt>
      <dd className="text-3xl font-bold tabular-nums sm:text-4xl">
        {value}
        {of !== undefined && <span className="text-lg font-normal text-muted"> of {of}</span>}
      </dd>
    </div>
  );
}

// Rings are age (newest in the middle), sectors are the kind of news. One dot per competitor: its latest signal.
function RadarChart({ blips }: { blips: Radar["blips"] }) {
  const C = 270;
  const R = [24, 105, 165, 220]; // centre gap, then the outer edge of each ring
  const cats = Object.keys(CATEGORIES) as Category[];
  const step = 360 / cats.length;
  const at = (deg: number, r: number) => {
    const a = (deg * Math.PI) / 180;
    return [C + r * Math.cos(a), C + r * Math.sin(a)] as const;
  };

  // Ring and sector are exact. Inside that cell dots are laid out by rank (newest innermost, alternating depth)
  // so that labels stay readable when several competitors land in the same cell.
  const dots = cats.flatMap((cat, i) =>
    RINGS.flatMap((days, ring) => {
      const cell = blips.filter((b) => {
        const age = b.signal.ageDays!;
        return b.signal.category === cat && age <= days && (ring === 0 || age > RINGS[ring - 1]);
      });
      return cell.map((b, k) => {
        const depth = cell.length === 1 ? 0.5 : 0.25 + 0.5 * (k % 2) + (0.2 * k) / cell.length;
        const r = R[ring] + (R[ring + 1] - R[ring]) * depth;
        const [x, y] = at(-90 + i * step + ((k + 0.5) / cell.length - 0.5) * (step - 14), r);
        return { ...b, x, y, left: x < C };
      });
    }),
  );
  const newest = Math.min(...dots.map((d) => d.signal.ageDays!));

  return (
    <svg viewBox="-90 -10 720 560" role="img" aria-label="Competitor radar" className="mx-auto w-full max-w-[700px] font-sans">
      {[3, 2, 1].map((i) => (
        <circle key={i} cx={C} cy={C} r={R[i]} fill="#fff" fillOpacity={0.9 - i * 0.12} stroke="#c7d7e9" strokeWidth={1.5} />
      ))}
      <circle cx={C} cy={C} r={6} fill="#3764e4" />
      {cats.map((cat, i) => {
        const [sx, sy] = at(-90 + (i - 0.5) * step, R[3]);
        const [lx, ly] = at(-90 + i * step, R[3] + 34);
        return (
          <g key={cat}>
            <line x1={C} y1={C} x2={sx} y2={sy} stroke="#c7d7e9" strokeDasharray="4 4" />
            <text x={lx} y={ly + 4} textAnchor={Math.abs(lx - C) < 5 ? "middle" : lx < C ? "end" : "start"} fontSize={13} fontWeight={700} fill="#292929">
              {CATEGORIES[cat]}
            </text>
          </g>
        );
      })}
      {["week", "month", "quarter"].map((t, i) => (
        // along the horizontal spoke, which is a sector boundary and so never has a dot on it
        <text key={t} x={C + R[i + 1] - 6} y={C - 6} textAnchor="end" fontSize={10} fontWeight={700} fill="#5f6673">
          {t}
        </text>
      ))}
      {dots.map((d) => (
        <a key={d.name} href={d.signal.url ?? "#signals"} target="_blank" rel="noopener noreferrer">
          <title>{`${d.name}: ${d.signal.headline} (${d.signal.when})`}</title>
          {d.signal.ageDays === newest && <circle cx={d.x} cy={d.y} r={11} fill="#ffc0d7" fillOpacity={0.6} />}
          <circle cx={d.x} cy={d.y} r={5.5} fill={d.signal.ageDays === newest ? "#ffc0d7" : "#3764e4"} stroke="#3764e4" strokeWidth={2} />
          <text x={d.x + (d.left ? -10 : 10)} y={d.y + 4} textAnchor={d.left ? "end" : "start"} fontSize={12} fontWeight={600} fill="#292929">
            {d.name}
          </text>
        </a>
      ))}
      {dots.length === 0 && (
        <text x={C} y={C + 50} textAnchor="middle" fontSize={13} fill="#5f6673">
          No competitor signals in the last {RINGS[2]} days.
        </text>
      )}
    </svg>
  );
}
