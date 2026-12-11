"""Plan and finish an hourly refresh of the records app from the app-data release.

The app's month files are stored as artifact assets (zip files, up to 1 GB in total); the page's own
files are only index.html, app.js, glossary.js and data/{manifest,docs,always}.json.

  APP_PART=records|companies chooses which app is synced (default records). The records app holds the month files and
  only the company counts; the companies app holds the company and people files and no months.
  python3 app_sync_plan.py plan <live_manifest.json|none> <out_dir>
      Downloads the new manifest and every zip whose content changed (by checksum) since the live
      manifest; prints {"upload": [{"name": ..., "path": ...}], "keep": {zip: url}, "stale_urls": [...]}.
  python3 app_sync_plan.py finish <out_dir> <urls.json>
      urls.json maps each uploaded zip name to the url upload_asset returned. Writes
      <out_dir>/data/manifest.json with month files pointing at asset urls, plus docs.json and always.json,
      and prints the list of files to publish.
"""
import json
import os
import pathlib
import subprocess
import sys

BASE = "https://github.com/argtool27/public-records/releases/download/app-data/"


CO_BASE = "https://github.com/argtool27/public-records/releases/download/app-data-co/"
IX_BASE = "https://github.com/argtool27/public-records/releases/download/app-data-ix/"


def fetch(name, dest):
    dest.parent.mkdir(parents=True, exist_ok=True)
    url = name.replace(" ", ".")  # GitHub stores spaces in asset names as dots
    bases = [CO_BASE] + [CO_BASE[:-1] + f"-{i}/" for i in range(2, 7)] + [BASE] if name.startswith(("co__", "pe__", "dt__")) else [IX_BASE] if name.startswith(("ix__", "im__")) else [BASE]  # company files moved to their own release (1,000-file limit)
    for i, b in enumerate(bases):
        r = subprocess.run(["curl", "-sSfL", "--retry", "3", "-o", str(dest), b + url])
        if r.returncode == 0:
            return
    raise subprocess.CalledProcessError(r.returncode, "curl " + url)


PART = os.environ.get("APP_PART", "records")


def split(new):
    """Keep only this app's part of the build manifest."""
    if PART == "companies":
        new["months"], new["always"] = [], []
        new.pop("ix", None)
        only = {c.strip() for c in os.environ.get("COUNTRIES", "").split(",") if c.strip()}
        if only and new.get("companies"):  # the company registers are split over two apps by region
            # files of a "set" (trade, leaks, gleif, sanctions...) are added to one app outside the build and carried over
            # from its live manifest: keep them whatever their country (offshore jurisdictions, "Sanctions lists")
            new["companies"]["shards"] = [x for x in new["companies"].get("shards", []) if x.get("country") in only or x.get("set")]
            have = only | {x["country"] for x in new["companies"]["shards"] if x.get("set")}
            new["companies"]["counts"] = {k: v for k, v in new["companies"].get("counts", {}).items() if any(k == c or k.startswith(c + " ") or k.startswith(c + "'") for c in have) or k.split(" ")[0] in {c.split(" ")[0] for c in only}}
    elif new.get("companies"):
        new["companies"] = {"counts": new["companies"].get("counts", {}), "errors": new["companies"].get("errors", []), "shards": []}
    return new


def plan(live_f, out):
    out.mkdir(parents=True, exist_ok=True)
    fetch("manifest.json", out / "manifest.full.json")
    new = split(json.loads((out / "manifest.full.json").read_text()))
    live = json.loads(pathlib.Path(live_f).read_text()) if live_f != "none" and os.path.exists(live_f) else {}
    if PART != "companies" and live.get("documents") and new.get("documents", 0) < 0.8 * live["documents"]:
        # a build that lost sources (GitHub's API limit, a site down) must not shrink the app: nothing is changed
        sys.exit(f"refusing to sync: the build has {new.get('documents')} documents, the app {live['documents']}; the next full build will be used")
    if PART == "companies" and live.get("companies"):
        # a register that came out empty in this build (a source or GitHub failing for a moment) keeps its live files
        key = lambda x: (x["country"], x["kind"], x.get("set", ""))  # "set": registers added outside the build (e.g. trade), kept as they are
        newg = {key(x) for x in new["companies"].get("shards", [])}
        keep = [x for x in live["companies"].get("shards", []) if key(x) not in newg]
        if keep:
            new["companies"]["shards"] = new["companies"].get("shards", []) + keep
            print("kept live files for", sorted({"|".join(x) for x in map(key, keep)}), file=sys.stderr)
        lc, nc = live["companies"].get("counts", {}), new["companies"].setdefault("counts", {})
        for k, v in lc.items():
            if v and not nc.get(k):
                nc[k] = v
        (out / "manifest.full.json").write_text(json.dumps(new, ensure_ascii=False))
    if PART != "companies" and live.get("ix"):  # keep each dataset's live search index until the build brings a new one for it
        new["ix"] = {**live["ix"], **(new.get("ix") or {})}
        (out / "manifest.full.json").write_text(json.dumps(new, ensure_ascii=False))
    if PART != "companies" and live.get("documents") and new.get("documents", 0) < 0.8 * live["documents"] and not os.environ.get("ALLOW_SHRINK"):
        raise SystemExit(f"the new build has {new.get('documents', 0):,} documents, against {live['documents']:,} live: looks like a partial build, so nothing is changed (set ALLOW_SHRINK=1 to accept it)")
    have = {}
    ixparts = lambda man: [f for k in (man.get("ix") or {}).values() for f in k.get("shards", []) + k.get("meta", [])]
    for m in live.get("months", []) + [{"parts": live.get("companies", {}).get("shards", [])}, {"parts": ixparts(live)}]:
        for p in m.get("parts", []):
            if p.get("url"):
                have[(p["zip"], p["sha"])] = p["url"]
    upload, keep, used = [], {}, set()
    # a dataset's search index is all or nothing: if any of its new files cannot be fetched (a later build replaced them),
    # keep the live index for that dataset this time
    for key, v in list((new.get("ix") or {}).items()):
        files = v.get("shards", []) + v.get("meta", [])
        try:
            for p in files:
                if (p["zip"], p["sha"]) not in have:
                    dest = out / "z" / p["zip"]
                    if not dest.exists():
                        fetch(p["zip"], dest)
        except subprocess.CalledProcessError as e:
            print(f"index for {key} not complete in the release ({e}); keeping the live one", file=sys.stderr)
            if live.get("ix", {}).get(key):
                new["ix"][key] = live["ix"][key]
            else:
                new["ix"].pop(key)
    (out / "manifest.full.json").write_text(json.dumps(new, ensure_ascii=False))
    for m in new["months"] + [{"parts": new.get("companies", {}).get("shards", [])}, {"parts": ixparts(new)}]:
        for p in m["parts"]:
            k = (p["zip"], p["sha"])
            if k in have:
                keep[p["zip"]] = have[k]
                used.add(have[k])
            else:
                dest = out / "z" / p["zip"]
                if not dest.exists():
                    fetch(p["zip"], dest)
                upload.append({"name": p["zip"], "path": str(dest.resolve()), "bytes": dest.stat().st_size})
    always_sha = ""
    if PART != "companies":  # the big always-loaded text file is an asset too, so the page itself stays small and opens fast
        dest = out / "z" / "always.json"
        fetch("always.json", dest)
        (out / "data").mkdir(parents=True, exist_ok=True)
        fetch("docs.json", out / "data" / "docs.json")
        always_sha = pack_always(out)  # zipped, with the largest sources' doc entries moved in so docs.json fits the page
        old_url = (live.get("always") or [""])[0]
        if live.get("always_sha") == always_sha and old_url.startswith("/_blob/"):
            keep["always.zip"] = old_url
            used.add(old_url)
        else:
            z = out / "z" / "always.zip"
            upload.append({"name": "always.zip", "path": str(z.resolve()), "bytes": z.stat().st_size})
            if old_url.startswith("/_blob/"):
                have[("always.json", "old")] = old_url
    stale = sorted(set(have.values()) - used)
    (out / "plan_state.json").write_text(json.dumps({"keep": keep, "always_sha": always_sha}))
    print(json.dumps({"upload": upload, "keep": len(keep), "stale_urls": stale, "batches": batch(upload)}))


LIMIT = 30 * 1048576  # page files and assets must each stay under 32 MiB


def pack_always(out):
    """Write z/always.zip ({"docs", "passages"}, deflated) and a docs.json small enough for the page.

    The page's loader unzips a single-entry zip and registers a file's "docs" as records, so the doc entries of the
    largest sources can travel with their passages instead of in data/docs.json. Returns a checksum of both inputs."""
    import hashlib
    import zipfile
    a = json.loads((out / "z" / "always.json").read_text())
    docs = json.loads((out / "data" / "docs.json").read_text())
    enc = lambda x: json.dumps(x, ensure_ascii=False, separators=(",", ":")).encode()
    by = {}
    for d in docs:
        by.setdefault(d.get("src", ""), []).append(d)
    moved = set()
    keep = docs
    while len(enc(keep)) > LIMIT:
        src = max((s for s in by if s not in moved), key=lambda s: len(enc(by[s])))
        moved.add(src)
        keep = [d for d in docs if d.get("src", "") not in moved]
    a["docs"] = (a.get("docs") or []) + [d for d in docs if d.get("src", "") in moved]
    body = enc(a)
    with zipfile.ZipFile(out / "z" / "always.zip", "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        z.writestr("always.json", body)
    if (out / "z" / "always.zip").stat().st_size > LIMIT:
        raise SystemExit(f"always.zip is {(out / 'z' / 'always.zip').stat().st_size >> 20} MiB, over the upload limit: split the always file in the build")
    (out / "data" / "docs.json").write_text(enc(keep).decode())
    if moved:
        print("doc entries moved into always.zip:", sorted(moved), file=sys.stderr)
    return hashlib.sha256(body).hexdigest()


def batch(files, limit=60 * 1048576, n=25):
    out, cur, size = [], [], 0
    for f in files:
        if cur and (size + f["bytes"] > limit or len(cur) >= n):
            out.append(cur)
            cur, size = [], 0
        cur.append({"name": f["name"], "path": f["path"]})
        size += f["bytes"]
    if cur:
        out.append(cur)
    return out


def finish(out, urls_f):
    new = split(json.loads((out / "manifest.full.json").read_text()))
    state = json.loads((out / "plan_state.json").read_text())
    keep = state["keep"]
    urls = dict(keep)
    urls.update(json.loads(pathlib.Path(urls_f).read_text()))
    months = []
    for m in new["months"]:
        parts = [dict(p, url=urls.get(p["zip"])) for p in m["parts"]]
        if all(p["url"] for p in parts):
            months.append(dict(m, parts=parts, files=[p["url"] for p in parts]))
    new["months"] = months
    if new.get("ix"):
        ix = {}
        for k, v in new["ix"].items():
            v = dict(v, shards=[dict(f, url=urls.get(f["zip"])) for f in v["shards"]], meta=[dict(f, url=urls.get(f["zip"])) for f in v["meta"]])
            if all(f["url"] for f in v["shards"] + v["meta"]):
                ix[k] = v
        new["ix"] = ix
    if new.get("companies"):
        sh = [dict(p, url=urls.get(p["zip"])) for p in new["companies"].get("shards", [])]
        new["companies"]["shards"] = [p for p in sh if p["url"]]
    d = out / "data"
    d.mkdir(parents=True, exist_ok=True)
    if PART != "companies" and not urls.get("always.zip"):  # the always file could not be uploaded: publishing would break the page
        raise SystemExit("always.zip was not uploaded; nothing to publish")
    (d / "manifest.json").write_text(json.dumps(new, ensure_ascii=False, indent=1))
    if PART == "companies":
        new["documents"] = 0
        (d / "manifest.json").write_text(json.dumps(new, ensure_ascii=False, indent=1))
        (d / "docs.json").write_text("[]")
        (d / "always.json").write_text("[]")
        print(json.dumps({"publish": [{"as": "data/docs.json", "path": str((d / "docs.json").resolve())},
                                      {"as": "data/manifest.json", "path": str((d / "manifest.json").resolve())}],
                          "remove": ["data/always.json"], "months_live": [m["month"] for m in months]}))
        return
    if not (d / "docs.json").exists():
        fetch("docs.json", d / "docs.json")
    if urls.get("always.zip"):
        new["always"] = [urls["always.zip"]]
        new["always_sha"] = state.get("always_sha", "")
        (d / "manifest.json").write_text(json.dumps(new, ensure_ascii=False, indent=1))
    print(json.dumps({"publish": [{"as": "data/docs.json", "path": str((d / "docs.json").resolve())},
                                  {"as": "data/manifest.json", "path": str((d / "manifest.json").resolve())}],
                      "remove": ["data/always.json"],
                      "months_live": [m["month"] for m in months]}))


if __name__ == "__main__":
    if sys.argv[1] == "plan":
        plan(sys.argv[2], pathlib.Path(sys.argv[3]))
    else:
        finish(pathlib.Path(sys.argv[2]), sys.argv[3])
