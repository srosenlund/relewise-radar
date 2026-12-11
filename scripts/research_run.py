#!/usr/bin/env python3
"""Run every prompt in prompts/ as a Parallel deep-research task, in parallel. Standard library only.

  python3 scripts/research_run.py <output-dir>            show the prompts and the cost, then ask before starting
  python3 scripts/research_run.py <output-dir> --yes      start without asking
  python3 scripts/research_run.py <output-dir> --dry-run  show the prompts and the cost, start nothing

Each prompt becomes <output-dir>/<name>.json (the full API result with sources) and <name>.md (the report).
A run cannot be cancelled once started and is billed, so read the prompts first.
Re-running skips prompts that already have a result in the output directory.
"""
import concurrent.futures as cf
import datetime, json, os, pathlib, sys, urllib.error

from parallel_api import call

ROOT = pathlib.Path(__file__).resolve().parent.parent
PROCESSOR = os.environ.get("PARALLEL_PROCESSOR", "ultra2x")
USD_PER_RUN = {"lite": 0.005, "base": 0.01, "core": 0.025, "core2x": 0.05, "pro": 0.10,
               "ultra": 0.30, "ultra2x": 0.60, "ultra4x": 1.20, "ultra8x": 2.40}


def prompts():
    """prompts/*.md plus the git-ignored prompts/private/*.md, each prefixed with prompts/_common.md."""
    today = datetime.date.today()
    common = (ROOT / "prompts/_common.md").read_text().strip().format(
        today=today.isoformat(), month_year=today.strftime("%B %Y"))
    files = sorted(ROOT.glob("prompts/*.md")) + sorted(ROOT.glob("prompts/private/*.md"))
    return {f.stem: common + " " + f.read_text().strip() for f in files if not f.name.startswith("_")}


def run(name, prompt, out):
    path = out / f"{name}.json"
    if path.exists():
        return name, "cached"
    run_id = call("POST", "/v1/tasks/runs", {
        "input": prompt,
        "processor": PROCESSOR,
        "task_spec": {"output_schema": {"type": "text"}},
    })["run_id"]
    print(name, run_id, flush=True)
    while True:  # the result call blocks until the run is done; 408/504 only mean "not yet"
        try:
            res = call("GET", f"/v1/tasks/runs/{run_id}/result?timeout=600", timeout=660)
            break
        except urllib.error.HTTPError as e:
            if e.code not in (404, 408, 504):
                raise
        except TimeoutError:
            pass
    path.write_text(json.dumps(res, indent=1, ensure_ascii=False))
    content = (res.get("output") or {}).get("content")
    if isinstance(content, str):
        (out / f"{name}.md").write_text(content)
    return name, (res.get("run") or {}).get("status")


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    if len(args) != 1:
        sys.exit(__doc__)
    out, todo = pathlib.Path(args[0]), prompts()
    for name, prompt in todo.items():
        print(f"--- {name}\n{prompt}\n")
    cost = len(todo) * USD_PER_RUN.get(PROCESSOR, 0)
    print(f"{len(todo)} runs on '{PROCESSOR}', about ${cost:.2f} in total. Runs cannot be cancelled.")
    if "--dry-run" in argv:
        return
    if "--yes" not in argv and input("Start? [y/N] ").strip().lower() != "y":
        sys.exit("Nothing started.")
    out.mkdir(parents=True, exist_ok=True)
    with cf.ThreadPoolExecutor(len(todo)) as ex:
        for name, status in ex.map(lambda kv: run(*kv, out), todo.items()):
            print("DONE", name, status, flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
