"use client";

import { useState } from "react";
import type { Prospect } from "@/lib/signals";

const LEVEL = { hot: ["Hot", "bg-pink text-blue"], warm: ["Warm", "bg-yellow-light text-ink"], cold: ["Cold", "bg-cream text-muted"] } as const;

function Pills<T extends string>({ options, value, onChange }: { options: T[]; value: T; onChange: (v: T) => void }) {
  return (
    <div className="inline-flex flex-wrap gap-1 self-start rounded-full bg-cream-light p-1.5">
      {options.map((o) => (
        <button
          key={o}
          type="button"
          aria-pressed={o === value}
          onClick={() => onChange(o)}
          className={`h-9 cursor-pointer rounded-full px-4 text-[13px] font-bold transition-colors ${
            o === value ? "bg-pink text-blue" : "bg-white text-muted hover:text-ink"
          }`}
        >
          {o}
        </button>
      ))}
    </div>
  );
}

export function Prospects({ prospects }: { prospects: Prospect[] }) {
  const countries = ["All", ...new Set(prospects.map((p) => p.country).filter(Boolean))];
  const [country, setCountry] = useState("All");
  const [level, setLevel] = useState("All");
  const shown = prospects.filter(
    (p) => (country === "All" || p.country === country) && (level === "All" || LEVEL[p.level][0] === level),
  );

  return (
    <>
      <div className="mb-8 flex flex-col justify-between gap-4 lg:flex-row lg:items-center">
        <h2 className="text-4xl">
          Prospects<span className="text-pink">.</span>
        </h2>
        <div className="flex flex-wrap gap-3">
          <Pills options={countries} value={country} onChange={setCountry} />
          <Pills options={["All", "Hot", "Warm"]} value={level} onChange={setLevel} />
        </div>
      </div>
      <div className="overflow-x-auto rounded-2xl border border-ice bg-white shadow-card">
        <table className="w-full min-w-[980px] text-left">
          <thead>
            <tr className="border-b border-ice-dark bg-ice-light text-[13px] font-bold text-muted">
              {["Company", "Country", "Platform", "Search today", "Fit", "Intent", "Why"].map((h) => (
                <th key={h} className="px-5 py-3.5">
                  {h}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-ice-dark">
            {shown.map((p) => (
              <tr key={p.domain} className="align-top">
                <td className="px-5 py-4">
                  <div className="text-[15px] font-bold">{p.name}</div>
                  <a href={`https://${p.domain}`} target="_blank" rel="noopener noreferrer" className="text-[13px] text-muted hover:text-blue">
                    {p.domain}
                  </a>
                  {p.advertising_protected === 1 && (
                    <div className="mt-1 text-[12px] font-bold text-muted" title="Advertising-protected in the company register">
                      No direct marketing
                    </div>
                  )}
                </td>
                <td className="px-5 py-4 whitespace-nowrap">{p.country}</td>
                <td className="px-5 py-4 text-muted">{p.platform || "Unknown"}</td>
                <td className="px-5 py-4">
                  <span className={`rounded-full px-3 py-1 text-[13px] font-bold whitespace-nowrap ${p.vendor ? "bg-pink text-blue" : "bg-cream text-muted"}`}>
                    {p.vendor || "None found"}
                  </span>
                </td>
                <td className="px-5 py-4">
                  <div className="flex items-center gap-2">
                    <div className="h-2 w-16 overflow-hidden rounded-full bg-ice">
                      <div className="h-full rounded-full bg-blue" style={{ width: `${p.fit}%` }} />
                    </div>
                    <span className="w-7 text-right text-[15px] font-bold tabular-nums">{p.fit}</span>
                  </div>
                </td>
                <td className="px-5 py-4">
                  <span className={`rounded-full px-3 py-1 text-[13px] font-bold ${LEVEL[p.level][1]}`}>{LEVEL[p.level][0]}</span>
                </td>
                <td className="max-w-xs px-5 py-4 text-[15px] text-muted">{p.reasons.map((r) => r.replace(/\.+$/, "")).join(". ")}</td>
              </tr>
            ))}
          </tbody>
        </table>
        {shown.length === 0 && <p className="px-5 py-6 text-muted">No prospects match these filters.</p>}
      </div>
      <p className="mt-3 text-[13px] text-muted">
        {shown.length} of {prospects.length} shown. &quot;None found&quot; means no known vendor in the page source; a vendor called from the server is not visible.
      </p>
    </>
  );
}
