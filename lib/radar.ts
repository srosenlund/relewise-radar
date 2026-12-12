import { cacheLife } from "next/cache";
import config from "@/radar.config.json";
import snapshot from "@/data/snapshot.json";

// Shapes returned by the Parallel Monitor API (only the fields the radar reads).
type RawMonitor = {
  monitor_id: string;
  status: string;
  frequency: string;
  processor: string;
  metadata?: Record<string, string> | null;
  created_at?: string;
  last_run_at?: string | null;
  settings?: { query?: string } | null;
};
type RawEvent = {
  event_id?: string;
  event_type: string;
  event_date?: string | null;
  output?: {
    content: unknown;
    basis?: { citations?: { url: string }[]; confidence?: string | null }[];
  };
};
type Raw = { monitors: RawMonitor[]; events: Record<string, RawEvent[]> };

export const CATEGORIES = {
  product_ai: "Product & AI",
  funding_ma: "Funding & M&A",
  customers: "Customers",
  people: "People",
  pricing: "Pricing",
  other: "Other news",
} as const;
export type Category = keyof typeof CATEGORIES;

export type Signal = {
  id: string;
  key: string; // monitor key from radar.config.json
  kind: "competitor" | "topic";
  label: string; // competitor or topic name
  headline: string;
  summary: string;
  category: Category;
  ageDays: number | null; // null when the event has no usable date
  when: string; // "Today", "3 days ago", "12 Oct"
  url: string | null;
  domain: string | null;
  confidence: string | null;
};

const DAY = 86_400_000;
const names = new Map<string, string>(
  [...config.competitors, ...config.topics].map((x) => [x.key, x.name]),
);

function relative(ms: number): string {
  const min = Math.max(0, Math.round(ms / 60_000));
  if (min < 1) return "just now";
  if (min < 60) return `${min} min ago`;
  if (min < 48 * 60) return `${Math.round(min / 60)}h ago`;
  return `${Math.round(min / 1440)} days ago`;
}

function dayLabel(ageDays: number | null, date: Date | null, precision: number): string {
  if (ageDays === null || !date) return "Undated";
  // A date given only as a year or a month is shown as such, not as a made-up day.
  if (precision === 4) return String(date.getUTCFullYear());
  if (precision === 7) return date.toLocaleDateString("en-GB", { month: "short", year: "numeric", timeZone: "UTC" });
  if (ageDays <= 0) return "Today";
  if (ageDays === 1) return "Yesterday";
  if (ageDays < 7) return `${ageDays} days ago`;
  return date.toLocaleDateString("en-GB", {
    day: "numeric",
    month: "short",
    ...(ageDays > 300 ? { year: "numeric" } : {}),
    timeZone: "UTC",
  });
}

// Accepts "2026-12-11", "2026-12" and "2026"; anything else is treated as undated.
function parseDate(value: unknown): Date | null {
  if (typeof value !== "string" || !/^\d{4}(-\d{2}){0,2}/.test(value)) return null;
  const [y, m = "01", d = "01"] = value.slice(0, 10).split("-");
  const date = new Date(`${y}-${m}-${d}T00:00:00Z`);
  return Number.isNaN(date.getTime()) ? null : date;
}

function toSignal(m: RawMonitor, e: RawEvent, now: number): Signal | null {
  if (e.event_type !== "event_stream" || !e.output) return null;
  const meta = m.metadata ?? {};
  const c = e.output.content;
  // Monitors created by scripts/monitors.py return JSON; a monitor without a schema returns plain text.
  const o = (typeof c === "object" && c !== null ? c : { headline: String(c) }) as Record<string, unknown>;
  // event_date is the day the monitor noticed the event. That is a fair stand-in for when it happened, except on
  // the monitor's first run, where the backfill reports months of history in one go.
  const backfill = e.event_date?.slice(0, 10) === m.created_at?.slice(0, 10);
  const rawDate = parseDate(o.date) ? String(o.date) : backfill ? null : e.event_date;
  const date = parseDate(rawDate);
  const ageDays = date ? Math.max(0, Math.floor((now - date.getTime()) / DAY)) : null;
  const basis = e.output.basis ?? [];
  const url = basis.flatMap((b) => b.citations ?? [])[0]?.url ?? null;
  const category = String(o.category ?? "other");
  return {
    id: e.event_id ?? `${m.monitor_id}-${String(o.headline)}`,
    key: meta.key ?? m.monitor_id,
    kind: meta.kind === "topic" ? "topic" : "competitor",
    label: names.get(meta.key ?? "") ?? meta.key ?? "Monitor",
    headline: String(o.headline ?? ""),
    summary: String(o.summary ?? ""),
    category: category in CATEGORIES ? (category as Category) : "other",
    ageDays,
    when: dayLabel(ageDays, date, String(rawDate).length),
    url,
    domain: url ? new URL(url).hostname.replace(/^www\./, "") : null,
    confidence: basis.find((b) => b.confidence)?.confidence ?? null,
  };
}

const RINGS = [7, 30, 90] as const; // days: this week, this month, this quarter

// Intent monitors report on prospects. They feed the private Signals page (scripts/hub.py) and never this public one.
const isPublic = (m: RawMonitor) => m.metadata?.radar === config.radar && m.metadata?.kind !== "intent";

function build(raw: Raw, now: number, live: boolean) {
  const monitors = raw.monitors.filter((m) => isPublic(m) && m.status === "active");
  const signals = monitors
    .flatMap((m) => (raw.events[m.monitor_id] ?? []).map((e) => toSignal(m, e, now)))
    .filter((s): s is Signal => s !== null)
    .sort((a, b) => (a.ageDays ?? Infinity) - (b.ageDays ?? Infinity));
  const within = (s: Signal, days: number) => s.ageDays !== null && s.ageDays <= days;

  const competitors = config.competitors.map((c) => {
    const own = signals.filter((s) => s.key === c.key && within(s, RINGS[2]));
    return { ...c, count: own.length, latest: own[0] as Signal | undefined };
  });
  const lastRun = Math.max(0, ...monitors.map((m) => (m.last_run_at ? Date.parse(m.last_run_at) : 0)));

  return {
    live,
    updated: new Date(now).toISOString().slice(11, 16) + " UTC",
    kpis: {
      monitors: monitors.length,
      signals30: signals.filter((s) => within(s, 30)).length,
      withNews: competitors.filter((c) => c.latest && within(c.latest, 30)).length,
      competitors: competitors.length,
      lastCheck: lastRun ? relative(now - lastRun) : "never",
    },
    blips: competitors
      .filter((c) => c.latest)
      .map((c) => ({ name: c.name, signal: c.latest! })),
    mostActive: [...competitors].sort((a, b) => b.count - a.count).slice(0, 6),
    topics: config.topics.map((t) => {
      const own = signals.filter((s) => s.key === t.key);
      return { key: t.key, name: t.name, count: own.filter((s) => within(s, RINGS[2])).length, latest: own[0] as Signal | undefined };
    }),
    signals: signals.slice(0, 60),
    monitors: monitors
      .map((m) => ({
        id: m.monitor_id,
        name: names.get(m.metadata?.key ?? "") ?? m.monitor_id,
        kind: m.metadata?.kind ?? "",
        query: m.settings?.query ?? "",
        frequency: m.frequency === "1d" ? "Daily" : m.frequency === "1w" ? "Weekly" : `Every ${m.frequency}`,
        processor: m.processor,
        lastRun: m.last_run_at ? relative(now - Date.parse(m.last_run_at)) : "never",
      }))
      .sort((a, b) => a.kind.localeCompare(b.kind) || a.name.localeCompare(b.name)),
  };
}
export type Radar = ReturnType<typeof build>;
export { RINGS };

async function api<T>(path: string): Promise<T> {
  const res = await fetch("https://api.parallel.ai" + path, {
    headers: { "x-api-key": process.env.PARALLEL_API_KEY! },
    cache: "no-store", // getRadar's "use cache" is the only cache; without this Next also keeps each response between builds
  });
  if (!res.ok) throw new Error(`Parallel ${path}: ${res.status}`);
  return res.json();
}

// Live when PARALLEL_API_KEY is set, otherwise the committed snapshot (data/snapshot.json).
// Cached for five minutes, so a page view never waits on the API and the key is used at most 12 times an hour.
export async function getRadar(): Promise<Radar> {
  "use cache";
  cacheLife({ stale: 300, revalidate: 300, expire: 86_400 });
  const now = Date.now();
  if (!process.env.PARALLEL_API_KEY) return build(snapshot as Raw, now, false);
  // ponytail: reads the first 1000 monitors and the 50 newest events of each; paginate with next_cursor if the radar outgrows that.
  const { monitors } = await api<{ monitors: RawMonitor[] }>("/v1/monitors?limit=1000");
  const mine = monitors.filter(isPublic);
  const events = await Promise.all(
    mine.map((m) => api<{ events: RawEvent[] }>(`/v1/monitors/${m.monitor_id}/events?limit=50`)),
  );
  return build(
    { monitors: mine, events: Object.fromEntries(mine.map((m, i) => [m.monitor_id, events[i].events])) },
    now,
    true,
  );
}
