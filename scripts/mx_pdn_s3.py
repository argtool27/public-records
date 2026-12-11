"""Mexico: Plataforma Digital Nacional, Sistema 3 (v2) — sanctioned public servants and private parties, through the
PDN's own public API wrapper (api.plataformadigitalnacional.org/s3-wrapper/api/v1, no authentication; source code at
github.com/PDNMX/api-wrapper-s3-v2). Four collections per provider (federal and state anticorruption secretariats):
faltas_graves_personas_morales (companies), faltas_graves_personas_fisicas (individuals), faltas_administrativas_graves and
faltas_administrativas_no_graves (public servants). Every field is kept as published. Stores
data/mx_pdn_s3/<collection>.jsonl.gz, re-read in full each run (records no longer served are kept, marked last_seen).
Usage: python3 mx_pdn_s3.py [collection ...]
"""
import gzip
import json
import sys
import urllib.parse

from common import DATA, Stop, get, load, now, save

BASE = "https://api.plataformadigitalnacional.org/s3-wrapper/api/v1"
SID = "mx_pdn_s3"
COLLECTIONS = ["faltas_graves_personas_morales", "faltas_graves_personas_fisicas", "faltas_administrativas_graves", "faltas_administrativas_no_graves"]
LIMIT = 100


def main(only):
    man = load(f"{SID}/manifest_{'_'.join(only) if only else 'all'}.json", {"source": "Mexico: Plataforma Digital Nacional, Sistema 3 (sanctioned public servants and private parties), v2 API", "url": "https://www.plataformadigitalnacional.org/sancionados"})
    providers = json.loads(get(BASE + "/providers", pause=1))["data"]
    print(f"{len(providers)} providers")
    today = now()[:10]
    stopped = False
    for coll in only or COLLECTIONS:
        path = DATA / SID / f"{coll}.jsonl.gz"
        have = {}
        if path.exists():
            for line in gzip.open(path, "rt", encoding="utf-8"):
                r = json.loads(line); have[r["_key"]] = r
        n = 0
        try:
            for p in providers:
                pid = p["id"]
                page, total = 1, None
                while True:
                    q = urllib.parse.urlencode({"page": page, "limit": LIMIT})
                    try:
                        res = json.loads(get(f"{BASE}/{coll}/{urllib.parse.quote(pid, safe='')}?{q}", pause=1.5, timeout=180))
                    except Stop:
                        raise
                    except Exception as e:
                        print(coll, pid, page, str(e)[:120]); break
                    if not res.get("success"):
                        print(coll, pid, "error", str(res.get("error"))[:120]); break
                    items = res.get("data") or []
                    pg = res.get("pagination") or {}
                    if total is None:
                        total = pg.get("totalItems")
                    for it in items:
                        key = f"{pid}:{it.get('id') or it.get('_id') or json.dumps(it, sort_keys=True)[:200]}"
                        it = dict(it); it["_provider"] = pid; it["_provider_name"] = p.get("name", ""); it["_key"] = key; it["_last_seen"] = today
                        have[key] = it; n += 1
                    if not pg.get("hasNextPage") or not items:
                        break
                    page += 1
                if total:
                    print(f"{coll} {pid}: {total} records, {page} pages")
        except Stop as e:
            print("stopped:", e); stopped = True
        path.parent.mkdir(parents=True, exist_ok=True)
        with gzip.open(path, "wt", encoding="utf-8") as fh:
            for r in have.values():
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
        man.setdefault("collections", {})[coll] = {"items": len(have), "read": n, "last_run": now()}
        print(f"{coll}: {n} read, {len(have)} held")
        if stopped:
            break
    man.update({"last_run": now(), "providers": [p["id"] for p in providers]})
    save(f"{SID}/manifest_{'_'.join(only) if only else 'all'}.json", man)


if __name__ == "__main__":
    main(sys.argv[1:])
