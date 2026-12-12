import { cacheLife } from "next/cache";
import sample from "@/data/signals.sample.json";

// The extract written by "python3 scripts/hub.py export". See docs/signals.md.
type Share = [name: string, percent: number];
export type Prospect = {
  domain: string;
  name: string;
  country: string;
  origin: "hub" | "findall"; // from the company dataset, or found by Parallel FindAll
  platform: string | null;
  vendor: string | null; // a competing search or personalization vendor, when one was seen
  size: string;
  fit: number; // 0-100
  intent: number; // 0-100
  level: "hot" | "warm" | "cold";
  reasons: string[];
  advertising_protected: number; // 1: no direct marketing to this company
};
export type BuyingSignal = {
  id: string;
  company: string | null;
  type: string;
  date: string;
  headline: string;
  summary: string;
  url: string | null;
  confidence: string | null;
};
export type SignalsData = {
  sample: boolean;
  updated: string;
  kpis: { customers: number; companies: number; scanned: number; prospects: number; active: number };
  profile: {
    customers: number;
    matched: number;
    own_detected: number;
    segment: Share[];
    platform: Share[];
    size: Share[];
    tech: Share[];
    industry: Share[];
  };
  prospects: Prospect[];
  events: BuyingSignal[];
  sources: { key: string; name: string; gives: string; rows: number; cost_usd: number; run_at: string }[];
  notes: string[];
};

// The real extract lives in a private Vercel Blob store and is only read when the page is also locked with a password
// (proxy.ts). With any of the three variables missing, the page shows the invented sample in data/signals.sample.json.
export async function getSignals(): Promise<SignalsData> {
  "use cache";
  cacheLife({ stale: 300, revalidate: 300, expire: 86_400 });
  const { SIGNALS_BLOB_URL: url, BLOB_READ_WRITE_TOKEN: token, SIGNALS_PASSWORD: password } = process.env;
  if (!url || !token || !password) return sample as unknown as SignalsData;
  const res = await fetch(url, { headers: { authorization: `Bearer ${token}` }, cache: "no-store" });
  if (!res.ok) throw new Error(`Signals extract: ${res.status}`);
  return res.json();
}
