# Relewise Radar: notes for coding agents

- `radar.config.json` is the single source for competitors, topics and queries. The Python scripts and the web app both read it.
- Checks: `pnpm lint`, `pnpm build`, `python3 scripts/monitors.py plan`, `python3 scripts/research_run.py out --dry-run`, `python3 scripts/hub.py selftest`, `python3 scripts/hub.py plan`. CI (`ci / gate`) runs the same six.
- `scripts/` is standard-library Python only. Do not add packages.
- These cost money and are never part of a check: `monitors.py sync` and `trigger`, `research_run.py` without `--dry-run`, and `hub.py lookalike`. A research run or a FindAll run cannot be undone. Ask a human first.
- `PARALLEL_API_KEY` is server-side only. Never import `lib/radar.ts` into a client component.
- `prompts/private/` and `hub/` are git-ignored. Do not commit files from them. `hub/` holds real companies: nothing from it goes into the repository, a pull request or an issue. `data/signals.sample.json` is written by `hub.py export --sample` and contains invented companies only.
- `/signals` shows real data only when `SIGNALS_PASSWORD` is set, and `proxy.ts` then locks it. Keep those two tied together. Link to `/signals` with a plain `<a>`, not `next/link`: a prefetch would be answered with the sign-in page. The sign-in is `app/signals/login/` (form), `app/signals/session/` (checks the password, sets the cookie) and `lib/session.ts`; those two addresses are the only ones under `/signals` that `proxy.ts` leaves open.
- Monitors of kind `intent` are about prospects. `lib/radar.ts` and `monitors.py snapshot` leave them out; keep it that way.

<!-- BEGIN:nextjs-agent-rules -->

## This is NOT the Next.js you know

This version has breaking changes — APIs, conventions, and file structure may all differ from your training data. Read the relevant guide in `node_modules/next/dist/docs/` (resolved from this file's directory; in monorepos the `next` package may not be visible from the repo root) before writing any code. Heed deprecation notices.

This block is written and re-added by `next dev` — verify at `node_modules/next/dist/server/lib/generate-agent-files.js`. Removing it from a diff only re-creates the uncommitted change; committing it with your work keeps the tree clean.

<!-- END:nextjs-agent-rules -->

<!-- BEGIN:nextjs-agent-upgrade -->

## Next.js upgrade reminders

Upgrade reminders emitted by this project's installed Next.js CLI during `next dev` or `next build` are part of the `experimental.agentUpgrade` workflow. Follow these reminders' instructions while respecting user instructions declining upgrades.

<!-- END:nextjs-agent-upgrade -->
