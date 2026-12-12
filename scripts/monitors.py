#!/usr/bin/env python3
"""Keep Parallel monitors in step with radar.config.json. Standard library only.

  python3 scripts/monitors.py plan             what sync would create, and the monthly cost (no API key needed)
  python3 scripts/monitors.py sync             create the monitors that are missing (safe to re-run)
  python3 scripts/monitors.py list             monitors that belong to this radar
  python3 scripts/monitors.py events [key]     latest detected events, optionally for one monitor
  python3 scripts/monitors.py trigger <key>    run one monitor now, outside its schedule
  python3 scripts/monitors.py cancel <key>     stop one monitor for good ("all" stops every radar monitor)
  python3 scripts/monitors.py snapshot <file>  save monitors + events as JSON (the web app's offline data)

A monitor is billed per check: lite $0.003, base $0.010, core $0.025.
Cancelling is permanent; run sync again to recreate a monitor.
"""
import json, pathlib, sys, urllib.parse

from parallel_api import call

ROOT = pathlib.Path(__file__).resolve().parent.parent
CONFIG = json.loads((ROOT / "radar.config.json").read_text())
RADAR = CONFIG["radar"]
USD_PER_CHECK = {"lite": 0.003, "base": 0.010, "core": 0.025}

# Every event comes back in this shape, so the web app never parses free text.
EVENT_SCHEMA = {
    "type": "json",
    "json_schema": {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "headline": {"type": "string", "description": "One plain English sentence, at most 100 characters, saying what happened."},
            "summary": {"type": "string", "description": "Two English sentences with the concrete facts: who, what and figures. Do not comment on the source or on missing information."},
            "company": {"type": "string", "description": "The company the event is mainly about."},
            # The API's own event_date is the day the monitor detected the event, which for backfilled events is the day
            # the monitor was created. Ask for the real date so the radar can place events in time.
            "date": {"type": "string", "description": "The day the event happened or was published, as YYYY-MM-DD (or YYYY-MM or YYYY if that is all the source gives). "
                     "An empty string if the source gives no date. Never guess, and never use today's date as a stand-in."},
            "category": {
                "type": "string",
                "enum": ["product_ai", "funding_ma", "customers", "people", "pricing", "other"],
                "description": "product_ai: launches and AI features. funding_ma: funding, acquisitions, ownership. "
                "customers: customer wins, losses, partnerships. people: leadership changes, hiring, layoffs. "
                "pricing: pricing and packaging. other: anything else.",
            },
        },
        "required": ["headline", "summary", "company", "date", "category"],
    },
}

# Intent monitors report buying signals about companies, so they also return the company's domain and their own categories.
INTENT_SCHEMA = json.loads(json.dumps(EVENT_SCHEMA))
INTENT_SCHEMA["json_schema"]["properties"] |= {
    "domain": {"type": "string", "description": "The website domain of the company the event is mainly about, such as example.com. An empty string if unknown."},
    "category": {
        "type": "string",
        "enum": ["replatforming", "new_leader", "vendor_switch", "expansion", "other"],
        "description": "replatforming: new e-commerce platform, relaunch or agency. new_leader: a new e-commerce, digital, marketing or "
        "technology lead. vendor_switch: choosing, replacing or tendering search or personalization. expansion: new markets, "
        "marketplace, retail media or a new webshop. other: anything else.",
    },
}
INTENT_SCHEMA["json_schema"]["required"].append("domain")


def wanted():
    """One monitor definition per competitor, per topic and per intent query in the config."""
    d = CONFIG["defaults"]
    out = []
    for c in CONFIG["competitors"]:
        out.append({"kind": "competitor", "query": CONFIG["competitor_query"].format(**c), **d, **c})
    for t in CONFIG["topics"]:
        out.append({"kind": "topic", **d, **t})
    for i in CONFIG.get("intent", []):
        out.append({"kind": "intent", **d, **i})
    for m in out:
        assert 0 < len(m["key"]) <= 512, m  # metadata values: at most 512 characters
        assert m["processor"] in USD_PER_CHECK, m
        assert m["frequency"][-1] in "hdw" and m["frequency"][:-1].isdigit(), m
    assert len({m["key"] for m in out}) == len(out), "keys in radar.config.json must be unique"
    return out


def checks_per_month(freq):
    hours = int(freq[:-1]) * {"h": 1, "d": 24, "w": 168}[freq[-1]]
    return 30 * 24 / hours


def mine(status="active"):
    """Monitors on this API key that carry this radar's metadata tag, by key."""
    out, cursor = {}, None
    while True:
        q = {"limit": 1000, "status": status, **({"cursor": cursor} if cursor else {})}
        page = call("GET", "/v1/monitors?" + urllib.parse.urlencode(q))
        for m in page.get("monitors", []):
            meta = m.get("metadata") or {}
            if meta.get("radar") == RADAR:
                out[meta.get("key")] = m
        cursor = page.get("next_cursor")
        if not cursor:
            return out


def events(monitor_id, limit=50):
    return call("GET", f"/v1/monitors/{monitor_id}/events?limit={limit}").get("events", [])


def slim(event):
    """Keep what the web app reads: the content, plus the first source and confidence. The rest is 90% of the size."""
    out = event.get("output")
    if out:
        out["basis"] = [{"citations": [{"url": c["url"]} for c in b.get("citations") or []][:1],
                         "confidence": b.get("confidence")} for b in (out.get("basis") or [])[:1]]
    return event


def plan():
    total = 0
    for m in wanted():
        cost = checks_per_month(m["frequency"]) * USD_PER_CHECK[m["processor"]]
        total += cost
        print(f"{m['key']:<14}{m['kind']:<12}{m['frequency']:<5}{m['processor']:<6}${cost:5.2f}/month  {m['query'][:70]}...")
    print(f"\n{len(wanted())} monitors, about ${total:.2f} per month.")


def sync():
    have = mine()
    for m in wanted():
        if m["key"] in have:
            print("exists ", m["key"], have[m["key"]]["monitor_id"])
            continue
        r = call("POST", "/v1/monitors", {
            "type": "event_stream",
            "frequency": m["frequency"],
            "processor": m["processor"],
            # include_backfill: the first run also returns a sample of recent events, so the radar is not empty on day one.
            "settings": {"query": m["query"], "output_schema": INTENT_SCHEMA if m["kind"] == "intent" else EVENT_SCHEMA, "include_backfill": True},
            "metadata": {"radar": RADAR, "kind": m["kind"], "key": m["key"]},
        })
        print("created", m["key"], r["monitor_id"])


def main(argv):
    cmd, arg = (argv + [None, None])[:2]
    if cmd == "plan":
        plan()
    elif cmd == "sync":
        sync()
    elif cmd == "list":
        for key, m in sorted(mine().items()):
            print(f"{key:<14}{m['monitor_id']}  {m['frequency']:<4}{m['processor']:<6}last run {m.get('last_run_at') or 'never'}")
    elif cmd == "events":
        for key, m in sorted(mine().items()):
            if arg in (None, key):
                for e in events(m["monitor_id"]):
                    if e["event_type"] == "event_stream":
                        c = e["output"]["content"]
                        c = c if isinstance(c, dict) else {"headline": c}
                        print(f"{c.get('date') or '(no date)':<12}{key:<14}{c['headline']}")
    elif cmd == "trigger" and arg:
        call("POST", f"/v1/monitors/{mine()[arg]['monitor_id']}/trigger")
        print("triggered", arg)
    elif cmd == "cancel" and arg:
        for key, m in mine().items():
            if arg in ("all", key):
                call("POST", f"/v1/monitors/{m['monitor_id']}/cancel")
                print("cancelled", key)
    elif cmd == "snapshot" and arg:
        # Intent events are about prospects and belong in the private hub (scripts/hub.py intent), never in the public snapshot.
        ms = [m for m in mine().values() if (m.get("metadata") or {}).get("kind") != "intent"]
        snap = {"monitors": ms, "events": {m["monitor_id"]: [slim(e) for e in events(m["monitor_id"])] for m in ms}}
        pathlib.Path(arg).write_text(json.dumps(snap, indent=1, ensure_ascii=False) + "\n")
        print("wrote", arg, f"({len(ms)} monitors)")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
