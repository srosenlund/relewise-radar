# Relewise Radar: notes for coding agents

- `radar.config.json` is the single source for competitors, topics and queries. The Python scripts and the web app both read it.
- Checks: `pnpm lint`, `pnpm build`, `python3 scripts/monitors.py plan`, `python3 scripts/research_run.py out --dry-run`. CI (`ci / gate`) runs the same four.
- `scripts/` is standard-library Python only. Do not add packages.
- These cost money and are never part of a check: `monitors.py sync` and `trigger`, and `research_run.py` without `--dry-run`. A research run cannot be cancelled. Ask a human first.
- `PARALLEL_API_KEY` is server-side only. Never import `lib/radar.ts` into a client component.
- `prompts/private/` is git-ignored. Do not commit files from it.

<!-- BEGIN:nextjs-agent-rules -->

## This is NOT the Next.js you know

This version has breaking changes — APIs, conventions, and file structure may all differ from your training data. Read the relevant guide in `node_modules/next/dist/docs/` (resolved from this file's directory; in monorepos the `next` package may not be visible from the repo root) before writing any code. Heed deprecation notices.

This block is written and re-added by `next dev` — verify at `node_modules/next/dist/server/lib/generate-agent-files.js`. Removing it from a diff only re-creates the uncommitted change; committing it with your work keeps the tree clean.

<!-- END:nextjs-agent-rules -->

<!-- BEGIN:nextjs-agent-upgrade -->

## Next.js upgrade reminders

Upgrade reminders emitted by this project's installed Next.js CLI during `next dev` or `next build` are part of the `experimental.agentUpgrade` workflow. Follow these reminders' instructions while respecting user instructions declining upgrades.

<!-- END:nextjs-agent-upgrade -->
