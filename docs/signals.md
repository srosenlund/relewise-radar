# Signals: who buys next

Signals is the sales side of the radar. It answers three questions:

1. **What do our customers have in common?** A profile built from the reference customers on our own website.
2. **Who else looks like that?** Prospects from a company dataset we already hold, plus new ones found by [Parallel FindAll](https://docs.parallel.ai/findall-api/findall-quickstart).
3. **Who is about to buy?** Signs on the prospect's own site (a competitor's search is running) and in the news (a replatforming, a new head of e-commerce).

Everything lands in one SQLite file, the **hub**, and one JSON extract that the page `/signals` shows behind a password.

```mermaid
flowchart LR
  DS["Company dataset: companies.csv, domains.csv, tech.csv"] --> HUB
  CU["Reference customers: customers.csv"] --> HUB
  SC["Site scan: home pages"] --> HUB
  FA["Parallel FindAll: lookalikes"] --> HUB
  MO["Parallel Monitor: buying signals"] --> HUB
  HUB[("hub/hub.sqlite")] -- "hub.py export" --> BLOB["signals.json in a private Vercel Blob store"]
  BLOB -- "read on the server" --> PAGE["/signals, behind a password"]
```

The code is in this repository. The data is not: `hub/` is git-ignored, and the page in the repository shows invented companies from [`data/signals.sample.json`](../data/signals.sample.json).

## Try it without any data

```bash
python3 scripts/hub.py plan       # every step and what it costs. Free, no key.
python3 scripts/hub.py selftest   # runs the whole pipeline on nine invented companies
pnpm dev                          # http://localhost:3000/signals shows the sample
```

## Run it on your own data

```bash
python3 scripts/hub.py import <folder>         # 1. load the company dataset
python3 scripts/hub.py customers customers.csv # 2. load your reference customers
python3 scripts/hub.py scan 2000               # 3. read home pages: customers first, then the busiest sites
python3 scripts/hub.py profile                 # 4. what the customers have in common
python3 scripts/hub.py lookalike preview       # 5. test the FindAll query on about ten candidates ($0.10 plus enrichment)
python3 scripts/hub.py lookalike run           #    the real run. Billed, cannot be undone, asks first.
python3 scripts/hub.py lookalike run --country Sweden --limit 20   # one market, fewer matches. Adds to earlier runs.
python3 scripts/monitors.py sync               # 6. create the intent monitors (once)
python3 scripts/hub.py intent                  #    copy their events into the hub
python3 scripts/hub.py score                   # 7. fit and intent for every prospect
python3 scripts/hub.py export hub/signals.json # 8. the extract the page reads
```

Steps 1 to 4, 7 and 8 are free and need no API key. Steps 5 and 6 need `PARALLEL_API_KEY`.

### The files you bring

| File | Columns | Notes |
| --- | --- | --- |
| `companies.csv` | `cvr, name, industry, employees, city, company_type, status, advertising_protected, start_date` | `cvr` is the company's registration number, or any id that `domains.csv` shares. |
| `domains.csv` | `cvr, domain, platform, traffic, title` | One row per webshop. `traffic` is a band; list your bands, busiest first, in `signals.traffic_bands`. |
| `tech.csv` | `domain, category, value, source, version, confidence, observed_at` | One row per technology seen on a domain, from any scanner. |
| `customers.csv` | `domain, name, segment, country, source_url` | Your reference customers. `segment` is `B2C` or `B2B`. |

Extra columns are ignored. Rows in `tech.csv` whose category contains `contact` are skipped on import: the hub describes companies, and contact details of people do not belong in it.

## What each step does

**Scan.** Fetches the home page of each site and looks for text patterns in the source: `cdn.clerk.io` means Clerk.io, `cdn.shopify.com` means Shopify. The patterns are in `signals.vendors` and `signals.platforms` in [`radar.config.json`](../radar.config.json); add a vendor by adding a line. A few thousand name lookups in a row can take a home or office resolver down, so the scan sends its lookups to a public DNS-over-HTTPS resolver (`signals.resolver`; leave it empty to use the machine's own). It reads three pages at a time and stops by itself when most of the last 40 pages failed, because that is the network and not the sites. Hosted platforms limit how fast one address may read their shops: Shopify answers `429 Too Many Requests` after a few hundred shops. The scan then waits and asks again, leaves the page for the next run if the answer stays the same, and stops after ten such pages. Run it again an hour later to continue. It sees what the first response contains, so a vendor that is called from the server, or loaded late by a tag manager, is missed. "None found" is a lower bound. A good check of the patterns: scan your own customers and count how many show your own product.

**Profile.** For the customers that are in the dataset: the share on each platform, in each size band, traffic band and industry, and the technologies they share (categories listed in `signals.profile_tech`).

**Lookalike.** One FindAll run. The objective and the match conditions are in `signals.lookalike`; your customers and the matches of earlier runs are sent as `exclude_list` so they are not returned. `{markets}` in the objective and the conditions is `signals.lookalike.markets`, or the country given with `--country`. A generator finds a limited number of candidates per run, so a run per country finds more than one run for all of them. Each match is then enriched with country, segment, platform, search vendor and size.

```bash
curl -X POST https://api.parallel.ai/v1beta/findall/runs \
  -H "x-api-key: $PARALLEL_API_KEY" -H "content-type: application/json" \
  -d '{
    "objective": "FindAll retailers headquartered in Sweden, Norway or Finland that sell from their own online store",
    "entity_type": "companies",
    "match_conditions": [{"name": "nordic_headquarters", "description": "The company is headquartered in Sweden, Norway or Finland."}],
    "generator": "base",
    "match_limit": 50,
    "exclude_list": [{"name": "A customer", "url": "https://customer.example"}]
  }'
# → {"findall_id": "findall_..."}

curl -X POST https://api.parallel.ai/v1beta/findall/runs/<findall_id>/enrich \
  -H "x-api-key: $PARALLEL_API_KEY" -H "content-type: application/json" \
  -d '{"processor": "core", "output_schema": {"type": "json", "json_schema": {"type": "object", "properties": {"country": {"type": "string"}}}}}'

curl https://api.parallel.ai/v1beta/findall/runs/<findall_id>/result -H "x-api-key: $PARALLEL_API_KEY"
```

The script refuses to start a run that can cost more than `signals.lookalike.max_usd`, and saves the full answer, with sources and reasoning for every match, in `hub/receipts/`. A run reports `completed` when matching is done; the enrichment of the last matches arrives a little later, so the script waits for it.

**Intent.** The four queries under `intent` in the config become monitors, exactly like the competitor monitors, with two differences: each event also returns the company's domain, and the events are kept out of the public radar and its snapshot. `hub.py intent` copies them into the hub.

**Score.** Two numbers per prospect, each with its reasons:

- **Fit**, 0 to 100: how common the prospect's platform, size, traffic band and industry are among the customers. The most common customer value of an attribute scores 100 for that attribute, and an unknown value scores 0, so a prospect we know little about cannot outrank one we know well. The score is the average. FindAll matches are compared on segment, size and platform, since the dataset's traffic band and industry code do not exist for them; `signals.platform_aliases` maps platform names from other sources to the dataset's names.
- **Intent**: 40 if the site runs a competing search or personalization vendor, 30 for a buying signal in the last 90 days, 20 for high traffic with no search vendor in the page source. The weights are in `signals.weights`. 60 or more is shown as hot, 30 or more as warm.

Sites where your own product is found are left out: they are customers already, just not public references. From the dataset, the best `signals.hub_prospects` companies are kept.

## The hub

`hub/hub.sqlite`, readable with any SQLite tool.

| Table | One row per | Filled by |
| --- | --- | --- |
| `companies`, `domains`, `tech` | company, webshop, technology seen on a webshop | `import`, and `scan` (rows with `source = 'signals_scan'`) |
| `customers` | reference customer | `customers` |
| `prospects` | prospect, with `origin` (`hub` or `findall`), `fit`, `intent` and `reasons` | `lookalike run`, `score` |
| `intent_events` | buying signal, with date, source link and the company's domain | `intent` |
| `sources` | data source: rows, cost and the day it last ran | every step |

```bash
sqlite3 hub/hub.sqlite "select value, count(*) from tech where source = 'signals_scan' and category = 'site_search' group by 1 order by 2 desc"
```

That one query is a market map: how many of the scanned shops run each search vendor.

## The page

`/signals` reads the extract on the server and caches it for five minutes. It needs three environment variables; with any of them missing it shows the sample.

| Variable | What it is |
| --- | --- |
| `SIGNALS_PASSWORD` | The password for the page. [`proxy.ts`](../proxy.ts) sends a visitor without a session to the sign-in page, `/signals/login`; the right password sets a cookie that lasts 30 days and stops working when the password changes. |
| `SIGNALS_BLOB_URL` | The URL of `signals.json` in a private Vercel Blob store. |
| `BLOB_READ_WRITE_TOKEN` | Added by Vercel when the store is connected to the project. |

```bash
vercel blob create-store <name> --access private --yes --environment production   # once
python3 scripts/hub.py export hub/signals.json
vercel blob put hub/signals.json --access private --pathname signals.json --force   # prints the URL for SIGNALS_BLOB_URL
```

To refresh the page, run `intent`, `score`, `export` and `vercel blob put` again. Nothing needs to be deployed.

Lines in `hub/notes.txt`, one per line, are shown under "Sources & setup" as terms of use. Use it for the conditions your dataset came with.

## Automation

The signals are refreshed automatically via GitHub Actions:

- **Daily Refresh** (`signals-refresh.yml`): Runs daily at 04:00 UTC. It pulls buying signals from Parallel Monitor, re-scores prospects, and exports `signals.json` to Vercel Blob.
- **Monthly Scan** (`signals-scan.yml`): Runs on the 1st of each month at 05:00 UTC. It re-scans the home pages of customers and prospects to detect vendor changes.

Both workflows maintain a persistent `hub.sqlite` file in the private Vercel Blob store to allow for incremental updates and historical intent data.

The workflows require `BLOB_READ_WRITE_TOKEN` and `PARALLEL_API_KEY` to be set as GitHub Secrets.

## What it costs

| Step | Price | This setup |
| --- | --- | --- |
| FindAll preview | $0.10 | about ten candidates |
| FindAll run, `base` | $0.25 plus $0.03 per match | 50 matches: $1.75 |
| Enrichment, `core` | $0.025 per match | 50 matches: $1.25 |
| Intent monitors, `base` | $0.010 per check | 4 monitors, daily: about $1.20 a month |
| Everything else | free | |

## Known limits

- The scan reads only the home page's first response. See "Scan" above.
- Fit compares a few attributes. It says "looks like our customers", not "will buy".
- FindAll matches and their enrichment are found by a model. Each match has its sources in `hub/receipts/`; check before acting on one.
- A company that is advertising-protected in the company register is marked "No direct marketing" on the page. The mark is a reminder, not a legal check.
