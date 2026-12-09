"""Plan an hourly refresh of the records app from the app-data release.

Usage: python3 app_sync_plan.py <live_manifest.json or "none"> <out_dir> [backfill_months]
Downloads the new manifest, decides which month files to publish (the two most recent months, months
whose size changed, and up to N older months not yet published), downloads those files into out_dir with
their served paths, writes out_dir/manifest.json listing only months that will be live, and prints a JSON
plan: {"batches": [[{"as": ..., "path": ...}, ...], ...]} with each batch at most 60 MB.
"""
import json
import os
import pathlib
import subprocess
import sys

BASE = "https://github.com/argtool27/public-records/releases/download/app-data/"


def fetch(name, dest):
    dest.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["curl", "-sSfL", "--retry", "3", "-o", str(dest), BASE + name], check=True)


def main():
    live_f, out = sys.argv[1], pathlib.Path(sys.argv[2])
    backfill = int(sys.argv[3]) if len(sys.argv) > 3 else 3
    out.mkdir(parents=True, exist_ok=True)
    fetch("manifest.json", out / "manifest.full.json")
    new = json.loads((out / "manifest.full.json").read_text())
    live = json.loads(pathlib.Path(live_f).read_text()) if live_f != "none" and os.path.exists(live_f) else {"months": []}
    live_months = {m["month"]: m for m in live.get("months", [])}
    months = new["months"]
    recent = {m["month"] for m in months[:2]}
    publish, keep, added_old = [], [], 0
    for m in months:
        lm = live_months.get(m["month"])
        if m["month"] in recent or (lm and (lm.get("bytes") != m["bytes"] or lm.get("files") != m["files"])):
            publish.extend(m["files"])
            keep.append(m)
        elif lm:
            keep.append(m)
        elif added_old < backfill:
            publish.extend(m["files"])
            keep.append(m)
            added_old += 1
    files = [("data/docs.json", "docs.json")] + [("data/" + a, a.replace("/", "__")) for a in new.get("always", [])] + [("data/" + f, f.replace("/", "__")) for f in publish]
    entries = []
    for served, asset in files:
        dest = out / served
        fetch(asset, dest)
        entries.append({"as": served, "path": str(dest.resolve()), "bytes": dest.stat().st_size})
    new["months"] = keep
    (out / "data").mkdir(parents=True, exist_ok=True)
    (out / "data" / "manifest.json").write_text(json.dumps(new, ensure_ascii=False, indent=1))
    entries.append({"as": "data/manifest.json", "path": str((out / "data" / "manifest.json").resolve()), "bytes": 0})
    batches, cur, size = [], [], 0
    for e in entries[:-1]:
        if cur and size + e["bytes"] > 60 * 1048576:
            batches.append(cur)
            cur, size = [], 0
        cur.append({"as": e["as"], "path": e["path"]})
        size += e["bytes"]
    cur.append({"as": entries[-1]["as"], "path": entries[-1]["path"]})  # manifest goes last, once its files are live
    batches.append(cur)
    print(json.dumps({"batches": batches, "months_live": [m["month"] for m in keep], "built_at": new.get("built_at"), "by_source": new.get("by_source")}))


if __name__ == "__main__":
    main()
