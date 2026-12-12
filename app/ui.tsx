// Shared by the radar (app/page.tsx) and the Signals page (app/signals/page.tsx).
export const card = "rounded-2xl border border-ice bg-white shadow-card";
export const label = "text-[13px] font-bold";

export function Kpi({ name, value, of }: { name: string; value: string | number; of?: number }) {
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
