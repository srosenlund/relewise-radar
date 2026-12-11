"""Minimal Parallel API client. Standard library only."""
import json, os, sys, urllib.error, urllib.request

BASE = "https://api.parallel.ai"


def call(method, path, body=None, timeout=60):
    key = os.environ.get("PARALLEL_API_KEY")
    if not key:
        sys.exit("Set PARALLEL_API_KEY (create one at https://platform.parallel.ai).")
    req = urllib.request.Request(
        BASE + path,
        method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"x-api-key": key, "content-type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read()
            return json.loads(raw) if raw else None
    except urllib.error.HTTPError as e:
        e.detail = e.read().decode(errors="replace")[:500]
        raise
