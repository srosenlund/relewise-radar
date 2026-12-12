# Relewise Radar

A worked example of using [Parallel](https://parallel.ai)'s web agents to keep an eye on competitors and a market. It has three parts:

1. **Research run.** A script that starts several deep-research tasks at once and saves each as a sourced markdown report. It is the script behind a market overview made in November 2026.
2. **Radar.** Sixteen always-on monitors (one per competitor, plus four market topics) and a small web app that shows what they find.
3. **Signals.** A prospecting view: what your reference customers have in common, who else looks like them, and who shows signs of buying. It runs on a private data hub and sits behind a password.

Live demo: **https://relewise-radar.vercel.app**

![The radar](docs/radar.png)

Everything is driven by one file, [`radar.config.json`](radar.config.json). Change the competitors or topics there and both the scripts and the web app follow.

> Unofficial demo. Not operated by Relewise. Signals are collected by a machine: follow the source link before acting on one.

## Quick start

You need Python 3.9+ (no packages), Node 20+ with pnpm, and a Parallel API key from [platform.parallel.ai](https://platform.parallel.ai).

```bash
git clone https://github.com/srosenlund/relewise-radar && cd relewise-radar
export PARALLEL_API_KEY=<your key>

python3 scripts/monitors.py plan    # what would be created and what it costs. Free.
python3 scripts/monitors.py sync    # create the monitors
python3 scripts/monitors.py events  # what they have found (the first run takes a few minutes)

pnpm install && pnpm dev            # the radar on http://localhost:3000
```

Without `PARALLEL_API_KEY` the web app shows the saved snapshot in `data/snapshot.json`, so you can look at it before you have a key. The full set-up, including deployment, is under [Setting it up from scratch](#setting-it-up-from-scratch).

## Part 1: the research run

```bash
python3 scripts/research_run.py out --dry-run   # print the prompts and the cost, start nothing
python3 scripts/research_run.py out             # asks before starting
```

Each file in [`prompts/`](prompts) becomes one task. The text in `prompts/_common.md` is put in front of every prompt. Results land in `out/<name>.md` (the report) and `out/<name>.json` (the full API answer with sources and reasoning). The five prompts here are the ones from the November run, word for word; they mention November 2026 in a few places, so update them before a new run.

**A run cannot be cancelled once it has started, and it is billed.** The default processor, `ultra2x`, costs $0.60 per task and takes 5 to 50 minutes. Set `PARALLEL_PROCESSOR=pro` ($0.10) for a cheaper, shallower run.

Your own prompts can also go in `prompts/private/`, which git ignores. The script picks them up as well.

The two API calls behind the script:

```bash
# start a run
curl -X POST https://api.parallel.ai/v1/tasks/runs \
  -H "x-api-key: $PARALLEL_API_KEY" -H "content-type: application/json" \
  -d '{"input": "<prompt>", "processor": "ultra2x", "task_spec": {"output_schema": {"type": "text"}}}'
# → {"run_id": "trun_..."}

# wait for the result (408 or 504 means "not done yet": call again)
curl "https://api.parallel.ai/v1/tasks/runs/<run_id>/result?timeout=600" -H "x-api-key: $PARALLEL_API_KEY"
```

## Part 2: monitors

A monitor is a question Parallel asks the web on a schedule. It reports only what is new since last time, with the source for each finding.

| Command | What it does |
| --- | --- |
| `monitors.py plan` | Lists the monitors the config asks for and the monthly cost. Needs no key. |
| `monitors.py sync` | Creates the monitors that do not exist yet. Safe to run again. |
| `monitors.py list` | Shows this radar's monitors and when each last ran. |
| `monitors.py events [key]` | Prints the latest findings, for all monitors or one (for example `algolia`). |
| `monitors.py trigger <key>` | Runs one monitor now, outside its schedule. |
| `monitors.py cancel <key>` | Stops one monitor for good. `cancel all` stops every monitor of this radar. |
| `monitors.py snapshot data/snapshot.json` | Saves monitors and events to a file, for the web app's offline mode. |

All commands are run as `python3 scripts/monitors.py ...`.

The scripts only touch monitors they created: each one carries the metadata tag `radar: relewise-radar`, and other monitors on the same API key are left alone.

The API calls behind the script:

```bash
# create a monitor
curl -X POST https://api.parallel.ai/v1/monitors \
  -H "x-api-key: $PARALLEL_API_KEY" -H "content-type: application/json" \
  -d '{
    "type": "event_stream",
    "frequency": "1d",
    "processor": "lite",
    "settings": {"query": "Algolia (algolia.com): product launches, funding, pricing changes, customer wins", "include_backfill": true},
    "metadata": {"radar": "relewise-radar", "kind": "competitor", "key": "algolia"}
  }'

curl "https://api.parallel.ai/v1/monitors?limit=1000"            -H "x-api-key: $PARALLEL_API_KEY"   # list
curl "https://api.parallel.ai/v1/monitors/<monitor_id>/events"   -H "x-api-key: $PARALLEL_API_KEY"   # findings
curl -X POST "https://api.parallel.ai/v1/monitors/<monitor_id>/trigger" -H "x-api-key: $PARALLEL_API_KEY"   # run now
curl -X POST "https://api.parallel.ai/v1/monitors/<monitor_id>/cancel"  -H "x-api-key: $PARALLEL_API_KEY"   # stop
```

Three things the script adds on top of the plain call, all in [`scripts/monitors.py`](scripts/monitors.py):

- **A fixed shape for every finding** (`output_schema`): headline, summary, company, date and category. The radar reads these fields directly and never has to interpret free text.
- **Backfill** (`include_backfill`): the first run also returns a sample of recent events, so a new radar is not empty.
- **The real date.** The API's own `event_date` is the day the monitor *noticed* something. The schema asks for the day it *happened*, and the radar uses that.

### Changing what is watched

Edit [`radar.config.json`](radar.config.json), then run `monitors.py sync`.

- **Add a competitor:** add `{"key": "...", "name": "...", "domain": "..."}` to `competitors`. It is watched with the shared `competitor_query`.
- **Add a market topic:** add an entry with its own `query` to `topics`.
- **Remove one:** delete it from the config and run `monitors.py cancel <key>`.
- **Change a query or frequency:** cancel that monitor and sync again. Sync only creates what is missing; it does not update existing monitors.

Write queries as plain sentences that say what you care about, not keyword lists. `frequency` is a number plus `h`, `d` or `w` (from `1h` to `30d`).

### Getting notified

The radar polls the API, which needs no extra infrastructure. If you would rather be pushed a message (Slack, email, a CRM), give a monitor a `webhook` when creating it; Parallel then calls your URL each time it finds something. See [Monitor webhooks](https://docs.parallel.ai/monitor-api/monitor-webhooks). This repository does not include a webhook receiver.

## Part 3: Signals

```bash
python3 scripts/hub.py plan       # every step and what it costs. Free, no key.
python3 scripts/hub.py selftest   # the whole pipeline on nine invented companies
```

Signals profiles your reference customers, finds companies that look like them (in a company dataset you hold, and on the web with Parallel FindAll), and ranks them by fit and by buying signals: a competitor's search running on their site, a replatforming or a new head of e-commerce in the news.

| Command | What it does |
| --- | --- |
| `hub.py import <folder>` | Loads a company dataset (three CSV files) into the hub, one SQLite file. |
| `hub.py customers <file.csv>` | Loads your reference customers. |
| `hub.py scan [limit]` | Reads home pages and notes the search vendor and platform each shows. |
| `hub.py profile` | What the customers have in common. |
| `hub.py lookalike preview` / `run` | Finds similar companies with Parallel FindAll. Billed; asks first. |
| `hub.py intent` | Copies events from the intent monitors into the hub. |
| `hub.py score` | Fit and intent for every prospect, with the reasons. |
| `hub.py export <file.json>` | Writes the extract the page `/signals` reads. |

![The Signals page on sample data](docs/signals.png)

The page at `/signals` shows the result. In this repository it shows invented companies; with real data it is locked with a password. The method, the file formats, the hub's tables and the set-up are in [docs/signals.md](docs/signals.md).

## How it is built

```mermaid
flowchart LR
  CFG["radar.config.json"] --> MS["scripts/monitors.py"]
  MS -- "create, cancel" --> MON
  RR["scripts/research_run.py"] -- "start, wait" --> TASK
  TASK --> OUT["Reports in out/"]
  subgraph Parallel
    MON["16 monitors, run daily"] --> EV[("Events")]
    TASK["Task API: deep research"]
  end
  EV -- "read on the server, cached 5 min" --> APP["Next.js app on Vercel"]
  APP --> WEB["Browser"]
  GH["GitHub repository"] -- "merge to main" --> APP
  GH -- "pull request" --> CI["GitHub Actions: ci / gate"]
```

| Component | What it does here | Where it is configured |
| --- | --- | --- |
| **Parallel Monitor API** | Runs each monitor on its schedule, removes duplicates and keeps the events. It is the only backend. | `radar.config.json`, applied with `scripts/monitors.py sync` |
| **Parallel Task API** | The one-off deep-research run. Not used by the web app. | `prompts/`, `scripts/research_run.py` |
| **Next.js 16 on Vercel** | Renders the radar and the Signals page on the server, styled with Tailwind CSS 4. | `app/`, `lib/radar.ts`, `lib/signals.ts`, `next.config.ts` |
| **GitHub** | Source code and pull requests. | |
| **GitHub Actions** | The `ci / gate` check on every pull request: lint, build, config check and a research dry run. It uses no secrets. | `.github/workflows/ci.yml` |
| **Vercel Git integration** | Deploys `main` to production and every pull request to a preview URL. | Vercel project settings |

The radar has exactly one secret, `PARALLEL_API_KEY`. The scripts read it from the shell; the web app reads it from an environment variable on Vercel. The Signals page adds a password and a private file store, described in [docs/signals.md](docs/signals.md).

What the radar does not have: a database, a login, a cron job, a queue, a webhook receiver or analytics. Parallel holds the monitors and their events, so there is no state of our own to run or back up. Signals keeps its state in one SQLite file on the machine that runs the scripts.

### What happens on a page view

1. The browser asks Vercel for the page.
2. On the server, `getRadar()` in [`lib/radar.ts`](lib/radar.ts) lists this radar's monitors and reads the 50 newest events of each from Parallel. The result is cached for five minutes, so most visits make no API call at all.
3. The page ([`app/page.tsx`](app/page.tsx)) is rendered to HTML and sent. The API key stays on the server. The only JavaScript that runs in the browser is the filter on the news list ([`app/news.tsx`](app/news.tsx)).

Without `PARALLEL_API_KEY`, step 2 reads `data/snapshot.json` instead and the top bar says "Snapshot data".

### What is on the page

- **Radar chart:** one dot per competitor, placed by its latest signal. Distance from the centre is age (this week, this month, this quarter); the sector is the kind of news.
- **Market:** the latest signal and a 90-day count for each topic.
- **News:** the 60 newest findings with source link and confidence, filterable.
- **Monitors:** what is running and when it last ran.

## Setting it up from scratch

You need three accounts: [Parallel](https://platform.parallel.ai) (pay as you go), GitHub and [Vercel](https://vercel.com). Vercel's free Hobby plan runs it, but that plan is for personal, non-commercial use; a company should use a Pro team.

1. **Get the code.** Fork or clone this repository into your own GitHub account.
2. **Create a Parallel API key** at platform.parallel.ai and export it: `export PARALLEL_API_KEY=<key>`.
3. **Choose what to watch.** Edit `radar.config.json`. Run `python3 scripts/monitors.py plan` to see the monitors and the monthly cost.
4. **Create the monitors.** `python3 scripts/monitors.py sync`. Each monitor runs once straight away; `python3 scripts/monitors.py events` shows results after a few minutes.
5. **Run the app locally.** Copy `.env.example` to `.env.local`, put the key in it, then `pnpm install && pnpm dev`. The top bar should say "Live from the Parallel Monitor API".
6. **Deploy.** In Vercel, choose *Add New → Project* and import the repository. Vercel detects Next.js; leave the build settings as they are. Under *Environment Variables*, add `PARALLEL_API_KEY` for Production, then deploy.
7. **Check it.** Open the production URL. The top bar says "Live", and the Monitors table lists your monitors.

After that, every merge to `main` deploys to production, and every pull request gets its own preview URL. Previews show the snapshot unless you also add the key for the Preview environment.

Optional:

- **Restrict access.** The page has `noindex` set, but the URL is public. Turn on [Deployment Protection](https://vercel.com/docs/deployment-protection) in the Vercel project to require a login.
- **Custom domain.** Add it under *Domains* in the Vercel project.
- **Protect `main`.** In GitHub, add a branch protection rule that requires the `gate` check.
- **Refresh the snapshot.** `python3 scripts/monitors.py snapshot data/snapshot.json`, then commit the file.

## What it costs

| Item | Price | This setup |
| --- | --- | --- |
| Monitor check, `lite` | $0.003 | 12 competitors, daily: about $1.08 a month |
| Monitor check, `base` | $0.010 | 4 topics, daily: about $1.20 a month |
| Research task, `ultra2x` | $0.60 | 5 prompts: $3.00 per run |
| Signals | see [docs/signals.md](docs/signals.md#what-it-costs) | about $3 for a FindAll run of 50, and $1.20 a month for 4 intent monitors |
| Vercel | Hobby (free) is enough technically; Pro for company use | One small project |

Prices are Parallel's list prices in December 2026; check [their pricing page](https://docs.parallel.ai/getting-started/pricing). `monitors.py plan` recalculates the monthly figure from your config.

## Taking this over

The demo runs on Stefan Rosenlund's Parallel key and Vercel account. To run it as your own:

1. Fork the repository, or ask for it to be transferred to your GitHub organisation.
2. Create your own Parallel API key and run `python3 scripts/monitors.py sync`. This creates a fresh set of monitors on your account.
3. Deploy to your own Vercel project with that key (see "Setting it up from scratch").
4. Set `repo` in `radar.config.json` to your repository's URL. The page's GitHub links use it.
5. Tell Stefan, so he can cancel the demo's monitors and remove the demo deployment.

Things you will probably want to change:

- **Name and tag.** `radar` in `radar.config.json` is the tag that marks which monitors belong to this radar.
- **Font.** The app uses Archivo as an open stand-in for Relewise's brand font, Italian Plate No2 Expanded. With a licence, swap it in `app/layout.tsx`. Colours are in `app/globals.css`.
- **Logo.** The header is a text wordmark; the Relewise logo is deliberately not in this repository.

## Layout

```
radar.config.json     competitors, topics and queries: the one file to edit
scripts/
  research_run.py     part 1: deep-research tasks
  monitors.py         part 2: create, list, read and cancel monitors
  hub.py              part 3: the Signals data hub
  parallel_api.py     the 20-line API client both use
prompts/              one file per research task
app/, lib/radar.ts    the web app
app/signals/, lib/signals.ts, lib/session.ts, proxy.ts   the Signals page, its sign-in and its password
.github/workflows/    the ci / gate check
data/snapshot.json    saved events, shown when no API key is set
data/signals.sample.json   invented companies for the Signals page
docs/signals.md       how Signals works and how to run it
design/DESIGN.md      design tokens and how the design was made
```

## Known limits

- The web app reads the 50 newest events per monitor and up to 1000 monitors. Beyond that, add pagination in `lib/radar.ts`.
- Categories and dates are assigned by the model and can be wrong. The source link is the authority.
- Nothing is stored. The radar shows what the Parallel API returns, which is about the 300 latest runs per monitor.
- There are no automated tests beyond CI's lint, build, config check and `hub.py selftest`.

## Licence

MIT. Parallel, Relewise and the companies named in the config are trademarks of their owners.
