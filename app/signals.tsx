"use client";

import { useState } from "react";
import type { Signal } from "@/lib/radar";

const FILTERS = {
  All: () => true,
  Competitors: (s: Signal) => s.kind === "competitor",
  Market: (s: Signal) => s.kind === "topic",
  Deals: (s: Signal) => s.category === "funding_ma" || s.key === "deals",
};
type Filter = keyof typeof FILTERS;

const GROUPS: [string, (age: number | null) => boolean][] = [
  ["This week", (a) => a !== null && a <= 7],
  ["This month", (a) => a !== null && a > 7 && a <= 30],
  ["Earlier", (a) => a === null || a > 30],
];

export function Signals({ signals }: { signals: Signal[] }) {
  const [filter, setFilter] = useState<Filter>("All");
  const shown = signals.filter(FILTERS[filter]);

  return (
    <>
      <div className="mb-8 flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <h2 className="text-4xl">
          Signals<span className="text-pink">.</span>
        </h2>
        <div className="inline-flex gap-1 self-start rounded-full bg-cream-light p-1.5 sm:self-auto">
          {(Object.keys(FILTERS) as Filter[]).map((f) => (
            <button
              key={f}
              type="button"
              aria-pressed={f === filter}
              onClick={() => setFilter(f)}
              className={`h-9 cursor-pointer rounded-full px-5 text-[13px] font-bold transition-colors ${
                f === filter ? "bg-pink text-blue" : "bg-white text-muted hover:text-ink"
              }`}
            >
              {f}
            </button>
          ))}
        </div>
      </div>

      {shown.length === 0 && <p className="text-muted">No signals yet. A new monitor reports after its first run.</p>}
      <div className="space-y-8">
        {GROUPS.map(([label, test]) => {
          const rows = shown.filter((s) => test(s.ageDays));
          if (rows.length === 0) return null;
          return (
            <div key={label}>
              <div className="mb-3 text-[13px] font-bold text-muted">{label}</div>
              <ul className="space-y-3">
                {rows.map((s) => (
                  <li
                    key={s.id}
                    className="flex flex-col justify-between gap-4 rounded-2xl border border-ice bg-white p-5 shadow-card md:flex-row md:items-center"
                  >
                    <div className="flex flex-1 flex-col gap-3 sm:flex-row sm:items-start sm:gap-4">
                      <span
                        className={`inline-flex shrink-0 items-center self-start rounded-full px-3.5 py-1.5 text-[13px] font-bold ${
                          s.kind === "topic" ? "bg-yellow-light text-ink" : "bg-ice text-blue"
                        }`}
                      >
                        {s.label}
                      </span>
                      <div>
                        <p className="font-bold">{s.headline}</p>
                        <p className="text-muted">{s.summary}</p>
                      </div>
                    </div>
                    <div className="flex shrink-0 items-center gap-4 text-[13px] md:justify-end">
                      {s.url && (
                        <a href={s.url} target="_blank" rel="noopener noreferrer" className="font-bold text-blue hover:underline">
                          {s.domain}
                        </a>
                      )}
                      {s.confidence && (
                        <span
                          className={`rounded-full px-2.5 py-0.5 font-bold ${
                            s.confidence === "high" ? "bg-green-light text-green-dark" : "bg-yellow-light text-ink"
                          }`}
                        >
                          {s.confidence}
                        </span>
                      )}
                      <span className="w-20 text-right text-muted tabular-nums">{s.when}</span>
                    </div>
                  </li>
                ))}
              </ul>
            </div>
          );
        })}
      </div>
    </>
  );
}
