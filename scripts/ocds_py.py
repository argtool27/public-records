"""Paraguay: public procurement records (DNCP open contracting API), from 2023 onwards, day by day.

Each day's records are stored as compressed JSON lines in a monthly release; a manifest tracks progress.
"""
import datetime as dt
import gzip
import json
import pathlib
import urllib.parse

from common import Stop, get, load, now, save, store_release

API = "https://www.contrataciones.gov.py/datos/api/v3/doc/search/processes"
SID = "py_dncp"


def main():
    man = load(f"{SID}/manifest.json", {"source": "Paraguay: DNCP public procurement (OCDS)", "days": {}})
    today = dt.date.today()
    days = [today - dt.timedelta(days=i) for i in range((today - dt.date(2023, 1, 1)).days + 1)]
    pending = {}
    try:
        for d in days:
            key = d.isoformat()
            if key in man["days"] and (today - d).days > 3:
                continue
            recs, page = [], 1
            while True:
                q = {"fecha_desde": key, "fecha_hasta": key, "items_per_page": 100, "page": page}
                j = json.loads(get(API + "?" + urllib.parse.urlencode(q)))
                batch = j.get("records") or []
                recs.extend(batch)
                if len(batch) < 100 or page > 200:
                    break
                page += 1
            pending.setdefault(key[:7], []).append((key, recs))
            man["days"][key] = {"records": len(recs), "fetched": now()}
    except Stop:
        pass
    for month, items in pending.items():
        f = pathlib.Path("/tmp") / f"{SID}_{month}_{now()[:13].replace(':', '')}.jsonl.gz"
        with gzip.open(f, "wt", encoding="utf-8") as fh:
            for key, recs in items:
                for r in recs:
                    fh.write(json.dumps(r, ensure_ascii=False) + "\n")
        ok = store_release(f"{SID}-{month[:4]}", f"Paraguay DNCP procurement {month[:4]}", f)
        for key, _ in items:
            man["days"][key]["asset"] = f.name
            man["days"][key]["stored"] = ok
        f.unlink()
    man["last_run"] = now()
    save(f"{SID}/manifest.json", man)
    print(SID, len(man["days"]), "days,", sum(v["records"] for v in man["days"].values()), "records")


if __name__ == "__main__":
    main()
