#!/usr/bin/env python3
"""The Signals data hub: one SQLite file with companies, their tech, your customers, prospects and buying signals.
Standard library only.

  python3 scripts/hub.py plan                     what each step does and costs (no API key or data needed)
  python3 scripts/hub.py import <folder>          load companies.csv, domains.csv and tech.csv into the hub
  python3 scripts/hub.py customers <file.csv>     load reference customers: domain,name,segment,country,source_url
  python3 scripts/hub.py scan [limit] [--retry]   fetch home pages; note the search vendor and platform they show
                                                  (--retry reads the pages that failed last time again)
  python3 scripts/hub.py profile                  what the customers have in common
  python3 scripts/hub.py lookalike preview|run [--country Sweden] [--limit 20]
                                                  find similar companies with Parallel FindAll (billed; asks first)
  python3 scripts/hub.py intent                   copy events from the intent monitors into the hub
  python3 scripts/hub.py score                    fit and intent for every prospect, with the reasons
  python3 scripts/hub.py export <file.json>       the extract the web app reads ("export --sample <file>" for demo data)
  python3 scripts/hub.py selftest                 check the logic on a tiny built-in data set

The hub file (hub/hub.sqlite) is private and git-ignored. A FindAll run is billed and cannot be undone.
"""
import collections, concurrent.futures, csv, datetime, json, pathlib, socket, sqlite3, sys, time, urllib.error, urllib.parse, urllib.request

import monitors
from parallel_api import call

ROOT = pathlib.Path(__file__).resolve().parent.parent
CONFIG = json.loads((ROOT / "radar.config.json").read_text())
S = CONFIG["signals"]
HUB = ROOT / "hub" / "hub.sqlite"
FINDALL_USD = {"preview": (0.10, 0.0), "base": (0.25, 0.03), "core": (2.00, 0.15), "pro": (10.00, 1.00)}  # fixed, per match
TASK_USD = {"lite": 0.005, "base": 0.010, "core": 0.025, "pro": 0.100}  # per enriched match
TODAY = datetime.date.today().isoformat()

SCHEMA = """
create table if not exists companies (cvr text primary key, name text, industry text, employees text, city text,
  company_type text, status text, advertising_protected integer, start_date text);
create table if not exists domains (cvr text, domain text primary key, platform text, traffic text, title text);
create table if not exists tech (domain text, category text, value text, source text, version text, confidence text, observed_at text);
create index if not exists tech_domain on tech (domain);
create table if not exists customers (domain text primary key, name text, segment text, country text, source_url text);
create table if not exists prospects (domain text primary key, name text, country text, origin text, platform text,
  vendor text, size text, fit integer, intent integer, reasons text, description text, source_url text,
  advertising_protected integer, observed_at text);
create table if not exists intent_events (id text primary key, domain text, company text, type text, date text,
  headline text, summary text, url text, confidence text);
create table if not exists sources (key text primary key, name text, gives text, rows integer, cost_usd real, run_at text);
create table if not exists meta (key text primary key, value text);
"""
ENRICH = {
    "type": "json",
    "json_schema": {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "country": {"type": "string", "description": "Country of the company's headquarters, in English."},
            "segment": {"type": "string", "enum": ["B2C", "B2B", "Both"], "description": "Who the online store sells to."},
            "ecommerce_platform": {"type": "string", "description": "Product name only of the e-commerce platform behind the online store, such as Shopify. 'Custom' if built in-house. An empty string if unknown."},
            "site_search_vendor": {"type": "string", "description": "Product names only of the third-party site search, product recommendation or personalization software the store uses, separated by commas. An empty string if in-house or unknown."},
            "employees": {"type": "string", "description": "Approximate number of employees as digits only, or an empty string if unknown."},
        },
        "required": ["country", "segment", "ecommerce_platform", "site_search_vendor", "employees"],
    },
}


def connect(path=HUB):
    if path != ":memory:":
        pathlib.Path(path).parent.mkdir(exist_ok=True)
    con = sqlite3.connect(path, timeout=300)  # a scan may be writing at the same time
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    return con


def norm(domain):
    """'https://www.Example.dk/shop' -> 'example.dk'."""
    d = (domain or "").strip().lower().split("://")[-1].split("/")[0]
    return d[4:] if d.startswith("www.") else d


def band(employees):
    try:
        n = int(float(employees))
    except (TypeError, ValueError):
        return "Unknown"
    return "1-9" if n < 10 else "10-49" if n < 50 else "50-249" if n < 250 else "250+"


def receipt(con, key, name, gives, rows, cost=0.0):
    con.execute("insert or replace into sources values (?,?,?,?,?,?)", (key, name, gives, rows, cost, TODAY))


def load(con, table, rows):
    """Insert dict rows into one of the three dataset tables. Columns the table does not have are ignored."""
    cols = [r["name"] for r in con.execute(f"pragma table_info({table})")]
    kept = 0
    for r in rows:
        # Contact details are personal data and do not belong in a company-level hub.
        if table == "tech" and "contact" in (r.get("category") or "").lower():
            continue
        if "domain" in r:
            r["domain"] = norm(r["domain"])
        con.execute(f"insert or replace into {table} values ({','.join('?' * len(cols))})", [r.get(c) or None for c in cols])
        kept += 1
    return kept


def import_folder(con, folder):
    folder = pathlib.Path(folder)
    con.execute("delete from companies")
    con.execute("delete from domains")
    con.execute("delete from tech where source != 'signals_scan'")
    counts = {}
    for table in ("companies", "domains", "tech"):
        with open(folder / f"{table}.csv", newline="", encoding="utf-8") as f:
            counts[table] = load(con, table, csv.DictReader(f))
        print(f"{table:<10}{counts[table]:>8} rows")
    receipt(con, "dataset", "Company dataset", "Companies, their webshop domains and the tech measured on them",
            counts["companies"])
    con.commit()


def import_customers(con, path):
    con.execute("delete from customers")
    with open(path, newline="", encoding="utf-8") as f:
        rows = [{**r, "domain": norm(r["domain"])} for r in csv.DictReader(f) if r.get("domain")]
    con.executemany("insert or replace into customers values (:domain,:name,:segment,:country,:source_url)", rows)
    known = con.execute("select count(*) from customers join domains using (domain)").fetchone()[0]
    receipt(con, "customers", "Reference customers", "The companies the profile is built from", len(rows))
    con.commit()
    print(f"{len(rows)} customers, {known} of them already in the dataset.")


# --- scan: which search vendor and platform does a home page show? ---

def fingerprint(html):
    """Names from the config whose patterns appear in the page source: (search vendors, platforms)."""
    html = html.lower()
    hit = lambda group: [x["name"] for x in S[group] if any(p in html for p in x["patterns"])]
    return hit("vendors"), hit("platforms")


def record_scan(con, domain, html):
    """Store one scan. html is None when the page could not be fetched."""
    con.execute("delete from tech where domain = ? and source = 'signals_scan'", (domain,))
    rows = [("_scan", "ok" if html is not None else "error")]
    if html is not None:
        vendors, platforms = fingerprint(html)
        rows += [("site_search", v) for v in vendors] + [("platform", p) for p in platforms]
    con.executemany("insert into tech values (?,?,?,'signals_scan',null,'page source',?)",
                    [(domain, c, v, TODAY) for c, v in rows])


LIMITED = "limited"  # fetch's answer when a site keeps saying "429 Too Many Requests"
WAITS = (0, 30, 120)  # seconds before each try of a page


def fetch(domain):
    """The home page's source, None if it cannot be read, or LIMITED.
    Hosted platforms limit how fast one address may read their shops, across all shops (Shopify answers 429).
    That says nothing about the site, so the page is asked for again after a pause."""
    for host in (domain, "www." + domain):
        for wait in WAITS:
            time.sleep(wait)
            try:
                # A name with æ, ø or å is asked for in its xn-- form.
                req = urllib.request.Request("https://" + host.encode("idna").decode(), headers={"User-Agent": "Mozilla/5.0 (compatible; signals-scan)"})
                with urllib.request.urlopen(req, timeout=8) as r:
                    return r.read(800_000).decode("utf-8", errors="replace")
            except urllib.error.HTTPError as e:
                if e.code != 429:
                    break
            except Exception:  # DNS failure, timeout, TLS error: all mean "could not read the page"
                break
        else:
            return LIMITED
    return None


def use_resolver(url):
    """Send name lookups to a public DNS-over-HTTPS resolver instead of the local one, for the rest of this process.
    A few thousand lookups in a row can take a home or office resolver down. A public resolver does not notice."""
    system, own, cache = socket.getaddrinfo, urllib.parse.urlsplit(url).hostname, {}

    def lookup(host, port, *args, **kwargs):
        if not isinstance(host, str) or host == own or host.replace(".", "").isdigit() or ":" in host:
            return system(host, port, *args, **kwargs)  # already an address, or the resolver itself
        if host not in cache:
            req = urllib.request.Request(f"{url}?name={urllib.parse.quote(host)}&type=A", headers={"accept": "application/dns-json"})
            with urllib.request.urlopen(req, timeout=8) as r:
                cache[host] = [a["data"] for a in json.load(r).get("Answer", []) if a["type"] == 1]
        if not cache[host]:
            raise socket.gaierror(socket.EAI_NONAME, "no address for " + host)
        return [(socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP, "", (ip, port)) for ip in cache[host]]

    socket.getaddrinfo = lookup


def scan(con, limit, retry=False):
    """Customers and prospects first, then dataset domains by traffic band, best band first. Skips what is already scanned."""
    if retry:
        con.execute("delete from tech where source = 'signals_scan' and domain in "
                    "(select domain from tech where source = 'signals_scan' and category = '_scan' and value = 'error')")
    order = " ".join(f"when '{b}' then {i}" for i, b in enumerate(S["traffic_bands"]))
    todo = [r[0] for r in con.execute(f"""
        select domain from (
          select domain, 0 rank from customers union all
          select domain, 1 from prospects where origin = 'findall' union all
          select domain, 2 + case traffic {order} else 99 end from domains)
        where domain not in (select domain from tech where source = 'signals_scan' and category = '_scan')
        group by domain order by min(rank), domain limit ?""", (limit,))]
    if S.get("resolver"):
        use_resolver(S["resolver"])
    print(f"Scanning {len(todo)} home pages, 3 at a time. Name lookups: {S.get('resolver') or 'the local resolver'}.")
    # ponytail: only the first response is read, so a vendor loaded later by a tag manager, or called from the
    # server (headless set-ups), is not seen. "None found" is a lower bound. A headless browser would see more.
    # A few sites in a hundred fail on their own. When most of the last 40 did, the network is the problem, not the sites.
    recent = collections.deque(maxlen=40)
    limited = 0
    try:
        with concurrent.futures.ThreadPoolExecutor(3) as pool:
            for i, (domain, html) in enumerate(zip(todo, pool.map(fetch, todo)), 1):
                if html is LIMITED:  # not recorded, so the next scan reads it
                    limited += 1
                    if limited >= 10:
                        con.commit()
                        pool.shutdown(cancel_futures=True)
                        sys.exit(f"The sites keep answering 429 Too Many Requests, after {i} pages. Stopped; run scan again in an hour.")
                    continue
                record_scan(con, domain, html)
                recent.append((domain, html is None))
                if len(recent) == recent.maxlen and sum(failed for _, failed in recent) > recent.maxlen / 2:
                    # Those failures say nothing about the sites, so they are forgotten and read again next time.
                    con.executemany("delete from tech where source = 'signals_scan' and domain = ?", [(d,) for d, failed in recent if failed])
                    con.commit()
                    pool.shutdown(cancel_futures=True)
                    sys.exit(f"Most of the last {recent.maxlen} pages failed, after {i} pages. That is the network, not the sites. "
                             "Stopped; run scan again later to continue.")
                if i % 100 == 0:
                    con.commit()
                    print(f"  {i}/{len(todo)}")
    finally:  # also when the scan stops early, so the receipt shows what was read
        con.commit()
        ok = con.execute("select count(*) from tech where source = 'signals_scan' and category = '_scan' and value = 'ok'").fetchone()[0]
        receipt(con, "scan", "Site scan", "Search vendor and platform seen in each home page's source", ok)
        con.commit()
        print(f"{ok} pages read in total." + (f" {limited} were rate-limited and are left for the next scan." if limited else ""))



def scanned(con, domain):
    """(read ok, search vendors, platforms) from the latest scan of a domain."""
    rows = con.execute("select category, value from tech where domain = ? and source = 'signals_scan'", (domain,)).fetchall()
    return (("_scan", "ok") in [tuple(r) for r in rows],
            [r["value"] for r in rows if r["category"] == "site_search"],
            [r["value"] for r in rows if r["category"] == "platform"])


# --- profile: what the customers have in common ---

def shares(values):
    """[(value, percent)] for the values that are known, most common first."""
    known = [v for v in values if v and v != "Unknown"]
    counts = {v: known.count(v) for v in set(known)}
    return [(v, round(100 * n / len(known))) for v, n in sorted(counts.items(), key=lambda x: (-x[1], x[0]))]


def profile(con):
    customers = con.execute("select * from customers").fetchall()
    matched = con.execute("""select c.domain, d.platform, d.traffic, co.employees, co.industry from customers c
        join domains d using (domain) left join companies co using (cvr)""").fetchall()
    tech = con.execute(f"""select value from tech where domain in (select domain from customers)
        and source != 'signals_scan' and category in ({','.join('?' * len(S['profile_tech']))})
        group by domain, value""", S["profile_tech"]).fetchall()
    own = [c["domain"] for c in customers if S["own"] in scanned(con, c["domain"])[1]]
    p = {
        "customers": len(customers),
        "matched": len(matched),
        "own_detected": len(own),
        "segment": shares([c["segment"] for c in customers]),
        "country": shares([c["country"] for c in customers]),
        "platform": shares([m["platform"] for m in matched]),
        "traffic": shares([m["traffic"] for m in matched]),
        "size": shares([band(m["employees"]) for m in matched]),
        "industry": shares([m["industry"] for m in matched]),
        "tech": [(v, round(100 * n / max(1, len(matched)))) for v, n in
                 sorted({t["value"]: [x["value"] for x in tech].count(t["value"]) for t in tech}.items(),
                        key=lambda x: (-x[1], x[0]))[:8]],
    }
    con.execute("insert or replace into meta values ('profile', ?)", (json.dumps(p),))
    con.commit()
    return p


def fit(attrs, p):
    """0-100: how common the prospect's values are among the customers, averaged over the attributes compared.
    The most common customer value of an attribute scores 100 for that attribute. An unknown value scores 0, so a
    prospect we know little about cannot outrank one we know well. A list of values scores their average."""
    scores = []
    for key, value in attrs.items():
        dist = dict(p.get(key) or [])
        if dist:
            values = value if isinstance(value, list) else [value]
            scores.append(sum(100 * dist.get(v, 0) / max(dist.values()) for v in values) / len(values))
    return round(sum(scores) / len(scores)) if scores else 0


# --- lookalike: Parallel FindAll ---

def lookalike(con, mode, yes, country=None, limit=None):
    """One FindAll run. A country narrows it to that market, and a limit lowers the number of matches paid for."""
    # {markets} in the objective and the conditions is the place the run looks in
    L = json.loads(json.dumps(S["lookalike"]).replace("{markets}", country or S["lookalike"]["markets"]))
    generator, limit = ("preview", 10) if mode == "preview" else (L["generator"], limit or L["match_limit"])
    fixed, per_match = FINDALL_USD[generator]
    most = fixed + limit * (per_match + TASK_USD[L["enrich_processor"]])
    # Customers are not prospects, and the prospects found so far are already in the hub.
    customers = con.execute("select name, domain from customers union select name, domain from prospects").fetchall()
    body = {
        "objective": L["objective"],
        "entity_type": "companies",
        "match_conditions": L["match_conditions"],
        "generator": generator,
        "match_limit": limit,
        "exclude_list": [{"name": c["name"], "url": "https://" + c["domain"]} for c in customers],
        "metadata": {"radar": CONFIG["radar"]},
    }
    print(f"FindAll, generator {generator}, up to {limit} matches, {len(customers)} known companies excluded.")
    print(f"Objective: {L['objective']}")
    print(f"Costs at most ${most:.2f}. A run is billed and cannot be undone.")
    if most > L["max_usd"]:
        sys.exit(f"That is above the limit of ${L['max_usd']} (signals.lookalike.max_usd). Nothing started.")
    if not yes and input("Start? Type yes: ").strip() != "yes":
        sys.exit("Nothing started.")
    run_id = call("POST", "/v1beta/findall/runs", body)["findall_id"]
    call("POST", f"/v1beta/findall/runs/{run_id}/enrich", {"processor": L["enrich_processor"], "output_schema": ENRICH})
    print("started", run_id)
    while True:
        time.sleep(20)
        status = call("GET", f"/v1beta/findall/runs/{run_id}")["status"]
        print(f"  {status['status']}: {status['metrics']}")
        if not status["is_active"]:
            break
    # The run reports "completed" when matching is done; the enrichment of the last matches arrives a little later.
    for _ in range(30):
        result = call("GET", f"/v1beta/findall/runs/{run_id}/result")
        matches = [c for c in result["candidates"] if c["match_status"] == "matched"]
        waiting = sum(1 for c in matches if "country" not in c["output"])
        if not waiting:
            break
        print(f"  waiting for enrichment of {waiting} matches")
        time.sleep(30)
    out = HUB.parent / "receipts"
    out.mkdir(exist_ok=True)
    (out / f"{run_id}.json").write_text(json.dumps(result, indent=1, ensure_ascii=False))
    cost = fixed + len(matches) * (per_match + TASK_USD[L["enrich_processor"]])
    for c in matches:
        print(f"  {c['name']:<32}{c.get('url', '')}")
    if mode == "run":
        store_matches(con, matches)
        before = con.execute("select cost_usd from sources where key = 'findall'").fetchone() or [0]
        stored = con.execute("select count(*) from prospects where origin = 'findall'").fetchone()[0]  # two matches can share a domain
        receipt(con, "findall", "Parallel FindAll", "Companies outside the dataset that match the customer profile",
                stored, before[0] + cost)  # all runs together
        con.commit()
    print(f"{len(matches)} matches, ${cost:.2f}." + ("" if mode == "run" else " Preview only: nothing stored."))


def store_matches(con, matches):
    """Adds the matches of one run to those of earlier runs."""
    for c in matches:
        value = lambda key: str((c.get("output", {}).get(key) or {}).get("value") or "")
        cites = [x["url"] for b in c.get("basis") or [] for x in b.get("citations") or []]
        con.execute("insert or replace into prospects values (?,?,?,'findall',?,?,?,0,0,'[]',?,?,0,?)",
                    (norm(c.get("url")), c["name"], value("country"), value("ecommerce_platform"), value("site_search_vendor"),
                     band(value("employees")), c.get("description") or "", cites[0] if cites else None, TODAY))
    # the segment is only used for fit, so it rides along in meta instead of a column of its own
    segments = json.loads((con.execute("select value from meta where key = 'findall_segments'").fetchone() or ["{}"])[0])
    segments.update({norm(c.get("url")): str((c.get("output", {}).get("segment") or {}).get("value") or "") for c in matches})
    con.execute("insert or replace into meta values ('findall_segments', ?)", (json.dumps(segments),))


# --- intent: events from the monitors of kind "intent" ---

def pull_intent(con):
    n = 0
    for key, m in monitors.mine().items():
        if (m.get("metadata") or {}).get("kind") != "intent":
            continue
        for e in monitors.events(m["monitor_id"]):
            c = (e.get("output") or {}).get("content")
            if e["event_type"] != "event_stream" or not isinstance(c, dict):
                continue
            basis = (e["output"].get("basis") or [{}])[0]
            url = ((basis.get("citations") or [{}])[0]).get("url")
            con.execute("insert or replace into intent_events values (?,?,?,?,?,?,?,?,?)",
                        (e.get("event_id") or f"{key}-{c.get('headline')}", norm(c.get("domain")), c.get("company"),
                         c.get("category") or "other", c.get("date") or "", c.get("headline"), c.get("summary"), url,
                         basis.get("confidence")))
            n += 1
    total = con.execute("select count(*) from intent_events").fetchone()[0]
    receipt(con, "monitor", "Parallel Monitor", "Dated buying signals with a source link, checked daily. The cost is per month.", total,
            sum(30 * monitors.USD_PER_CHECK[m.get("processor", "base")] for m in CONFIG["intent"]))
    con.commit()
    print(f"{n} events read, {total} in the hub.")


# --- score: fit and intent, with the reasons ---

def recent(date, days=90):
    try:
        y, m, d = (date + "-01-01")[:10].split("-")
        return (datetime.date.today() - datetime.date(int(y), int(m), int(d))).days <= days
    except ValueError:
        return bool(date) is False  # undated events count: a monitor only reports what is new


def intent_of(con, domain, vendors, top_traffic):
    """(score, reasons, competitor vendor or ''). The rules and weights are in radar.config.json."""
    W = S["weights"]
    score, reasons = 0, []
    rivals = [v for v in vendors if v != S["own"]]
    if rivals:
        score += W["competitor"]
        reasons.append(f"Runs {rivals[0]}")
    events = [e for e in con.execute("select headline, date from intent_events where domain = ?", (domain,)) if recent(e["date"])]
    if events:
        score += W["event"]
        reasons.append(f"Signal: {events[0]['headline']}")
    if top_traffic and not vendors:
        score += W["greenfield"]
        reasons.append("High traffic, no search vendor in the page source")
    return score, reasons, rivals[0] if rivals else ""


def score(con):
    p = json.loads(con.execute("select value from meta where key = 'profile'").fetchone()[0])
    top = set(S["traffic_bands"][:2])
    con.execute("delete from prospects where origin = 'hub'")
    rows = []
    for d in con.execute("""select d.domain, d.platform, d.traffic, d.title, co.name, co.employees, co.industry, co.advertising_protected
            from domains d left join companies co using (cvr)
            where d.domain not in (select domain from customers)
              and d.domain in (select domain from tech where source = 'signals_scan' and category = '_scan' and value = 'ok')""").fetchall():
        ok, vendors, _ = scanned(con, d["domain"])
        if S["own"] in vendors:
            continue  # already a customer, just not a public reference
        f = fit({"platform": d["platform"], "traffic": d["traffic"], "size": band(d["employees"]), "industry": d["industry"]}, p)
        i, reasons, rival = intent_of(con, d["domain"], vendors, d["traffic"] in top)
        rows.append((d["domain"], d["name"] or d["title"] or d["domain"], S["home_market"], d["platform"], rival,
                     band(d["employees"]), f, i, json.dumps(reasons or ["No signal yet"]), "", None, d["advertising_protected"] or 0, TODAY))
    rows.sort(key=lambda r: (-r[7], -r[6], r[0]))
    con.executemany("insert or replace into prospects values (?,?,?,'hub',?,?,?,?,?,?,?,?,?,?)", rows[: S["hub_prospects"]])
    segments = json.loads((con.execute("select value from meta where key = 'findall_segments'").fetchone() or ["{}"])[0])
    groups = {r[0].split(".")[0] for r in con.execute("select domain from customers")}
    for r in con.execute("select * from prospects where origin = 'findall'").fetchall():
        ok, vendors, platforms = scanned(con, r["domain"])
        # The scan sees the page itself and wins; otherwise the vendors FindAll named, if they are ones the config knows.
        named = (r["vendor"] or "").lower()
        vendors = vendors or [v["name"] for v in S["vendors"] if any(a.lower() in named for a in [v["name"], *v.get("aliases", [])])]
        if S["own"] in vendors:
            con.execute("delete from prospects where domain = ?", (r["domain"],))  # already a customer
            continue
        i, reasons, rival = intent_of(con, r["domain"], vendors, False)
        if r["domain"].split(".")[0] in groups:
            reasons.append("Same group as a reference customer")
        segment = segments.get(r["domain"])
        platform = (platforms or [r["platform"]])[0]
        f = fit({"segment": ["B2C", "B2B"] if segment == "Both" else segment, "size": r["size"],
                 "platform": S.get("platform_aliases", {}).get(platform, platform)}, p)
        con.execute("update prospects set fit = ?, intent = ?, reasons = ?, vendor = ?, platform = ? where domain = ?",
                    (f, i, json.dumps(reasons or ["Matches the customer profile"]), rival, (platforms or [r["platform"]])[0], r["domain"]))
    con.commit()
    print(f"{con.execute('select count(*) from prospects').fetchone()[0]} prospects scored.")


# --- export: the extract the web app reads ---

def level(intent):
    return "hot" if intent >= 60 else "warm" if intent >= 30 else "cold"


def export(con, sample=False):
    one = lambda sql: con.execute(sql).fetchone()[0]
    p = json.loads((con.execute("select value from meta where key = 'profile'").fetchone() or ["{}"])[0])
    notes = HUB.parent / "notes.txt"
    prospects = [{**dict(r), "reasons": json.loads(r["reasons"]), "level": level(r["intent"])}
                 for r in con.execute("select * from prospects order by intent desc, fit desc, domain")]
    return {
        "sample": sample,
        "updated": TODAY,
        "kpis": {
            "customers": one("select count(*) from customers"),
            "companies": one("select count(*) from companies"),
            "scanned": one("select count(*) from tech where source = 'signals_scan' and category = '_scan' and value = 'ok'"),
            "prospects": len(prospects),
            "active": sum(1 for x in prospects if x["level"] != "cold"),
        },
        "profile": p,
        "prospects": prospects,
        "events": [dict(r) for r in con.execute("select * from intent_events order by date desc limit 60")],
        "sources": [dict(r) for r in con.execute("select * from sources order by key")],
        # Free-text lines shown under "Sources & setup", for example the terms the dataset came with.
        "notes": [] if sample or not notes.exists() else [x.strip() for x in notes.read_text().splitlines() if x.strip()],
    }


# --- selftest and plan ---

def fixture():
    """A hub in memory with invented companies. Also the source of the web app's sample data."""
    con = connect(":memory:")
    shops = [  # cvr, name, domain, platform, traffic, employees, industry, home page source
        ("1", "Nordhavn Interior", "nordhavn-interior.example", "Shopify", "2-5%", "120", "Furniture retail", "relewise.js"),
        ("2", "Kvist & Co", "kvist.example", "Shopify", "2-5%", "80", "Furniture retail", "api.relewise.com"),
        ("3", "Fjordline Sport", "fjordline.example", "Shopify", "2-5%", "95", "Sporting goods retail", "<script src=cdn.clerk.io>"),
        ("4", "Lumen Apotek", "lumen.example", "Magento 2", "1%", "300", "Pharmacy", "plain page"),
        ("5", "Bryggen Vin", "bryggen.example", "WooCommerce", "26-50%", "4", "Wine retail", "helloretail.com/widget"),
        ("6", "Tove Garn", "tovegarn.example", "WooCommerce", "51-100%", "1", "Yarn retail", None),
        ("7", "Aalborg Tools", "aalborg-tools.example", "Magento 2", "2-5%", "60", "Tools wholesale", "x.algolianet.com"),
        ("8", "Havnens Cykler", "havnenscykler.example", "Shopify", "6-25%", "22", "Bicycle retail", "plain page"),
        ("9", "Solgaard Have", "solgaard.example", "Shopify", "2-5%", "140", "Garden retail", "cdn.doofinder.com"),
    ]
    load(con, "companies", [{"cvr": s[0], "name": s[1], "employees": s[5], "industry": s[6], "advertising_protected": "1" if s[0] == "5" else ""} for s in shops])
    load(con, "domains", [{"cvr": s[0], "domain": "https://www." + s[2] + "/", "platform": s[3], "traffic": s[4]} for s in shops])
    kept = load(con, "tech", [
        {"domain": "kvist.example", "category": "Marketing automation", "value": "Klaviyo", "source": "scan"},
        {"domain": "nordhavn-interior.example", "category": "Marketing automation", "value": "Klaviyo", "source": "scan"},
        {"domain": "kvist.example", "category": "ecommerce_contact_name", "value": "A Person", "source": "scan"},
    ])
    assert kept == 2, "contact rows must not reach the hub"
    con.executemany("insert into customers values (?,?,?,?,?)", [
        ("nordhavn-interior.example", "Nordhavn Interior", "B2C", "Denmark", None),
        ("kvist.example", "Kvist & Co", "B2C", "Denmark", None),
        ("grossist.example", "Aalborg Grossist", "B2B", "Denmark", None)])
    for s in shops:
        record_scan(con, s[2], s[7])
    match = lambda name, url, description, **fields: {"name": name, "url": url, "description": description,
                                                      "output": {k: {"value": v} for k, v in fields.items()}}
    store_matches(con, [
        match("Bergstrand Bygg", "https://www.bergstrand.example", "Building supplies online.", country="Sweden", segment="B2B",
              ecommerce_platform="Litium", site_search_vendor="", employees="400"),
        match("Lumi Koti", "https://lumikoti.example/fi", "Home and interior retailer.", country="Finland", segment="B2C",
              ecommerce_platform="Shopify", site_search_vendor="Klevu", employees="90"),
    ][:1])
    store_matches(con, [  # a second run adds to the first
        match("Lumi Koti", "https://lumikoti.example/fi", "Home and interior retailer.", country="Finland", segment="B2C",
              ecommerce_platform="Shopify", site_search_vendor="Klevu", employees="90"),
    ])
    con.executemany("insert into intent_events values (?,?,?,?,?,?,?,?,?)", [
        ("e1", "fjordline.example", "Fjordline Sport", "replatforming", TODAY, "Fjordline Sport moves its webshop to a new platform",
         "The retailer has announced a replatforming project with go-live next year.", "https://news.example/fjordline", "high"),
        ("e2", "aalborg-tools.example", "Aalborg Tools", "new_leader", TODAY, "Aalborg Tools appoints a new head of e-commerce",
         "The wholesaler has hired a head of e-commerce to rebuild its B2B webshop.", "https://news.example/aalborg-tools", "medium"),
        ("e3", "nordlys.example", "Nordlys Outdoor", "expansion", TODAY, "Nordlys Outdoor opens its online store in Sweden and Norway",
         "The outdoor retailer now ships to two new countries from a shared catalogue.", "https://news.example/nordlys", "high"),
    ])
    receipt(con, "dataset", "Company dataset", "Companies, their webshop domains and the tech measured on them", len(shops))
    receipt(con, "customers", "Reference customers", "The companies the profile is built from", 3)
    receipt(con, "scan", "Site scan", "Search vendor and platform seen in each home page's source", 8)
    receipt(con, "findall", "Parallel FindAll", "Companies outside the dataset that match the customer profile", 2, 0.36)
    receipt(con, "monitor", "Parallel Monitor", "Dated buying signals with a source link, checked daily. The cost is per month.", 3, 1.20)
    return con


def selftest():
    assert norm("https://www.Example.dk/shop") == "example.dk"
    assert [band(x) for x in ("3", "49", "250", None, "n/a")] == ["1-9", "10-49", "250+", "Unknown", "Unknown"]
    assert fingerprint("<script src='https://cdn.clerk.io/clerk.js'>")[0] == ["Clerk.io"]
    global WAITS
    WAITS, real, calls = (0, 0), urllib.request.urlopen, []

    def busy(req, timeout=None):
        calls.append(req.full_url)
        raise urllib.error.HTTPError(req.full_url, 429 if "busy" in req.full_url else 403, "", {}, None)

    urllib.request.urlopen = busy
    try:
        assert fetch("busy.example") is LIMITED and len(calls) == 2, "a 429 is asked again, then reported as limited"
        assert fetch("closed.example") is None and len(calls) == 4, "another error is tried once per host name"
    finally:
        urllib.request.urlopen = real
    con = fixture()
    p = profile(con)
    assert (p["customers"], p["matched"], p["own_detected"]) == (3, 2, 2), p
    assert p["platform"] == [("Shopify", 100)] and p["tech"] == [("Klaviyo", 100)], p
    score(con)
    out = export(con, sample=True)
    by = {x["domain"]: x for x in out["prospects"]}
    assert "kvist.example" not in by and "tovegarn.example" not in by, "customers and unread pages are not prospects"
    assert by["fjordline.example"]["level"] == "hot" and by["fjordline.example"]["vendor"] == "Clerk.io", by["fjordline.example"]
    assert by["fjordline.example"]["fit"] > by["bryggen.example"]["fit"], "same platform, size and traffic as the customers must fit better"
    assert by["lumen.example"]["reasons"] == ["High traffic, no search vendor in the page source"], by["lumen.example"]
    assert by["bergstrand.example"]["origin"] == "findall" and by["bryggen.example"]["advertising_protected"] == 1
    assert by["lumikoti.example"]["vendor"] == "Klevu" and by["aalborg-tools.example"]["level"] == "hot"
    assert by["lumikoti.example"]["fit"] == 100 and by["bergstrand.example"]["fit"] == 16, "unknown and unseen values score 0"
    assert fit({"size": "250+", "segment": ["B2C", "B2B"], "platform": None}, {"size": [("250+", 50)], "segment": [("B2C", 60), ("B2B", 30)], "platform": [("X", 9)]}) == 58
    assert json.dumps(out) == json.dumps(export(con, sample=True)), "the export must be deterministic"
    assert "A Person" not in json.dumps(out)
    print("selftest ok")


def plan():
    L = S["lookalike"]
    fixed, per_match = FINDALL_USD[L["generator"]]
    run = fixed + L["match_limit"] * (per_match + TASK_USD[L["enrich_processor"]])
    monthly = sum(30 * monitors.USD_PER_CHECK[m.get("processor", "base")] for m in CONFIG["intent"])
    assert run <= L["max_usd"], "signals.lookalike: the configured run costs more than max_usd"
    assert "{markets}" in L["objective"] and "{markets}" in json.dumps(L["match_conditions"]), "signals.lookalike: say where with {markets}"
    for x in S["vendors"] + S["platforms"]:
        assert x["name"] and all(p == p.lower() and len(p) > 3 for p in x["patterns"]), x  # patterns are matched in lower case
    assert S["own"] in [v["name"] for v in S["vendors"]], "signals.own must be one of signals.vendors"
    print("import, customers, scan, profile, score, export: free, no API key")
    print(f"scan: {len(S['vendors'])} search vendors and {len(S['platforms'])} platforms are looked for in each home page")
    print("lookalike preview: $0.10 plus enrichment, about 10 candidates")
    print(f"lookalike run: at most ${run:.2f} ({L['generator']}, {L['match_limit']} matches, {L['enrich_processor']} enrichment), limit ${L['max_usd']}")
    print(f"intent: {len(CONFIG['intent'])} monitors, about ${monthly:.2f} per month (created by monitors.py sync)")


def main(argv):
    cmd, arg, extra = (argv + [None, None, None])[:3]
    if cmd == "plan":
        plan()
    elif cmd == "selftest":
        selftest()
    elif cmd == "export" and arg == "--sample" and extra:
        con = fixture()
        profile(con)
        score(con)
        pathlib.Path(extra).write_text(json.dumps(export(con, sample=True), indent=1, ensure_ascii=False) + "\n")
        print("wrote", extra)
    elif cmd == "import" and arg:
        import_folder(connect(), arg)
    elif cmd == "customers" and arg:
        import_customers(connect(), arg)
    elif cmd == "scan":
        scan(connect(), int(arg if arg and arg.isdigit() else 500), "--retry" in argv)
    elif cmd == "profile":
        print(json.dumps(profile(connect()), indent=1, ensure_ascii=False))
    elif cmd == "lookalike" and arg in ("preview", "run"):
        option = lambda name: argv[argv.index(name) + 1] if name in argv[:-1] else None
        lookalike(connect(), arg, "--yes" in argv, option("--country"), int(option("--limit") or 0))
    elif cmd == "intent":
        pull_intent(connect())
    elif cmd == "score":
        score(connect())
    elif cmd == "export" and arg:
        pathlib.Path(arg).write_text(json.dumps(export(connect()), ensure_ascii=False) + "\n")
        print("wrote", arg)
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
