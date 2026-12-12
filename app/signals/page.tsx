import type { Metadata } from "next";
import Link from "next/link";
import config from "@/radar.config.json";
import { getSignals, type SignalsData } from "@/lib/signals";
import { Kpi, card, label } from "../ui";
import { Prospects } from "./prospects";

export const metadata: Metadata = { title: "Signals · Relewise Radar" };

const TYPES: Record<string, string> = {
  replatforming: "Replatforming",
  new_leader: "New leader",
  vendor_switch: "Vendor switch",
  expansion: "Expansion",
  other: "Other",
};
const W = config.signals.weights;

// "2026-12-11" -> "11 Dec 2026". A date given as a year or a month is shown as it came.
function day(value: string): string {
  if (!/^\d{4}-\d{2}-\d{2}/.test(value)) return value || "Undated";
  return new Date(value.slice(0, 10) + "T00:00:00Z").toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
}

export default async function Page() {
  const data = await getSignals();
  const { kpis, profile } = data;

  return (
    <>
      <div className={`mx-auto flex max-w-[1440px] items-center justify-between px-2 pb-3 text-white ${label}`}>
        <span>{data.sample ? "Sample data. The companies are invented." : "Private. For use inside Relewise only."}</span>
        <span className="flex items-center gap-2">
          <span className={`inline-block size-2.5 rounded-full ${data.sample ? "bg-yellow" : "bg-green"}`} />
          Updated {day(data.updated)}
        </span>
      </div>

      <main className="mx-auto max-w-[1440px] overflow-hidden rounded-2xl bg-white shadow-xl">
        <header className="mx-auto flex max-w-7xl items-center justify-between px-6 py-4">
          <Link href="/" className="text-[22px] font-extrabold tracking-tight text-blue [font-stretch:120%]">
            Relewise Radar
          </Link>
          <nav className="hidden items-center gap-8 text-[15px] font-bold text-muted md:flex">
            <Link href="/" className="transition-colors hover:text-blue">
              Radar
            </Link>
            {["Profile", "Prospects", "Buying signals", "Sources"].map((s) => (
              <a key={s} href={`#${s.toLowerCase().replace(" ", "-")}`} className="transition-colors hover:text-blue">
                {s}
              </a>
            ))}
          </nav>
          <a
            href={`${config.repo}/blob/main/docs/signals.md`}
            className="hidden h-[45px] items-center rounded-full border-2 border-blue px-6 text-[15px] font-bold whitespace-nowrap text-blue transition-colors hover:bg-ice-light sm:inline-flex"
          >
            How it works
          </a>
        </header>

        <section className="mx-auto max-w-7xl px-6 pb-12 pt-14 text-center">
          <h1 className="mb-4 text-4xl sm:text-5xl">
            Who buys next<span className="text-pink">.</span>
          </h1>
          <p className="mx-auto mb-12 max-w-2xl text-lg text-muted">
            Companies that look like the customers Relewise already has, ranked by how well they fit and by signs that they are about to buy.
          </p>
          <dl className="grid grid-cols-2 gap-4 text-left sm:gap-6 lg:grid-cols-4">
            <Kpi name="Reference customers" value={kpis.customers} />
            <Kpi name="Companies in the hub" value={kpis.companies.toLocaleString("en-GB")} />
            <Kpi name="Home pages read" value={kpis.scanned.toLocaleString("en-GB")} />
            <Kpi name="Prospects with a signal" value={kpis.active} of={kpis.prospects} />
          </dl>
        </section>

        <section id="profile" className="mx-auto max-w-7xl px-3 py-8 sm:px-6">
          <div className="rounded-[3rem] bg-ice p-6 lg:p-12">
            <h2 className="mb-2 text-4xl">
              Who buys Relewise<span className="text-blue">.</span>
            </h2>
            <p className="mb-8 max-w-3xl text-muted">
              Built from {profile.customers} public reference customers. {profile.matched} of them are in the company dataset, and the
              page source of {profile.own_detected} shows Relewise, which is how the scan is checked.
            </p>
            <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
              <Bars title="Segment" rows={profile.segment} />
              <Bars title="Platform" rows={profile.platform} />
              <Bars title="Employees" rows={profile.size} />
              <Bars title="Shared tech" rows={profile.tech} />
            </div>
          </div>
        </section>

        <section id="prospects" className="mx-auto max-w-7xl px-6 py-12">
          <Prospects prospects={data.prospects} />
        </section>

        <section id="buying-signals" className="mx-auto max-w-7xl px-6 py-12">
          <h2 className="mb-8 text-4xl">
            Buying signals<span className="text-yellow">.</span>
          </h2>
          {data.events.length === 0 && <p className="text-muted">No signals yet. A new monitor reports after its first run.</p>}
          <ul className="space-y-3">
            {data.events.map((e) => (
              <li key={e.id} className={`${card} flex flex-col justify-between gap-4 p-5 md:flex-row md:items-center`}>
                <div className="flex flex-1 flex-col gap-3 sm:flex-row sm:items-start sm:gap-4">
                  <span className={`inline-flex shrink-0 items-center self-start rounded-full bg-ice px-3.5 py-1.5 text-blue ${label}`}>
                    {TYPES[e.type] ?? TYPES.other}
                  </span>
                  <div>
                    <p className="font-bold">{e.headline}</p>
                    <p className="text-muted">{e.summary}</p>
                  </div>
                </div>
                <div className="flex shrink-0 items-center gap-4 text-[13px] md:justify-end">
                  {e.url && (
                    <a href={e.url} target="_blank" rel="noopener noreferrer" className="font-bold text-blue hover:underline">
                      {new URL(e.url).hostname.replace(/^www\./, "")}
                    </a>
                  )}
                  {e.confidence && (
                    <span className={`rounded-full px-2.5 py-0.5 font-bold ${e.confidence === "high" ? "bg-green-light text-green-dark" : "bg-yellow-light text-ink"}`}>
                      {e.confidence}
                    </span>
                  )}
                  <span className="w-24 text-right text-muted tabular-nums">{day(e.date)}</span>
                </div>
              </li>
            ))}
          </ul>
        </section>

        <section id="sources" className="mx-auto max-w-7xl px-6 py-12">
          <h2 className="mb-8 text-4xl">
            Sources &amp; setup<span className="text-green">.</span>
          </h2>
          <div className={`${card} overflow-x-auto`}>
            <table className="w-full min-w-[720px] text-left">
              <thead>
                <tr className={`border-b border-ice-dark bg-ice-light text-muted ${label}`}>
                  {["Source", "What it gives", "Rows", "Cost", "Last run"].map((h) => (
                    <th key={h} className="px-6 py-3.5">
                      {h}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-ice-dark">
                {data.sources.map((s) => (
                  <tr key={s.key}>
                    <td className="px-6 py-4 text-[15px] font-bold whitespace-nowrap">{s.name}</td>
                    <td className="px-6 py-4 text-muted">{s.gives}</td>
                    <td className="px-6 py-4 tabular-nums">{s.rows.toLocaleString("en-GB")}</td>
                    <td className="px-6 py-4 whitespace-nowrap tabular-nums">{s.cost_usd ? `$${s.cost_usd.toFixed(2)}` : "Free"}</td>
                    <td className="px-6 py-4 whitespace-nowrap tabular-nums">{day(s.run_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="mt-6 grid gap-6 lg:grid-cols-2">
            <div className={`${card} p-6`}>
              <h3 className="mb-3 text-[22px]">How the scores work</h3>
              <p className="text-muted">
                <b className="text-ink">Fit</b> is how common the company&apos;s platform, size, traffic and industry are among the
                reference customers, from 0 to 100. <b className="text-ink">Intent</b> adds {W.competitor} when the site runs a
                competing search or personalization vendor, {W.event} for a buying signal in the last 90 days, and {W.greenfield} for
                high traffic with no search vendor in the page source. 60 or more is hot, 30 or more is warm.
              </p>
            </div>
            {data.notes.length > 0 && (
              <div className={`${card} p-6`}>
                <h3 className="mb-3 text-[22px]">Terms of use</h3>
                <ul className="list-disc space-y-1.5 pl-5 text-muted">
                  {data.notes.map((n) => (
                    <li key={n}>{n}</li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        </section>

        <footer className="mt-8 bg-cream-light">
          <p className="mx-auto max-w-7xl px-6 py-6 text-muted">
            Unofficial demo. Not operated by Relewise. Scores are machine-made from public pages; check a company before acting on one.
          </p>
        </footer>
      </main>
    </>
  );
}

function Bars({ title, rows }: { title: string; rows: SignalsData["profile"]["segment"] }) {
  return (
    <div className={`${card} p-6`}>
      <h3 className={`mb-4 text-muted ${label}`}>{title}</h3>
      {rows.length === 0 && <p className="text-[13px] text-muted">No data.</p>}
      <ol className="space-y-3">
        {rows.slice(0, 5).map(([name, percent]) => (
          <li key={name}>
            <div className="mb-1 flex justify-between gap-3 text-[15px]">
              <span className="truncate font-bold">{name}</span>
              <span className="tabular-nums text-muted">{percent}%</span>
            </div>
            <div className="h-2 overflow-hidden rounded-full bg-ice">
              <div className="h-full rounded-full bg-blue" style={{ width: `${percent}%` }} />
            </div>
          </li>
        ))}
      </ol>
    </div>
  );
}
