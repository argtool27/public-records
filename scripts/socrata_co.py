"""Colombia: SECOP II contracts (datos.gov.co open data, Socrata API), from 2023 onwards.

Rows are fetched month by month (by contract signature date) and stored as compressed CSV per month in a
release; a small manifest records counts. Recent months are re-fetched to pick up late additions.
"""
import csv
import datetime as dt
import gzip
import io
import json
import pathlib
import urllib.parse

from common import Stop, get, load, now, save, store_release

DATASETS = {"co_secop2_contracts": ("jbjy-vk9h", "fecha_de_firma", "Colombia: SECOP II contracts")}
PAGE = 50000


def months():
    m = dt.date(2023, 1, 1)
    today = dt.date.today().replace(day=1)
    out = []
    while m <= today:
        out.append(m)
        m = (m.replace(day=28) + dt.timedelta(days=4)).replace(day=1)
    return out


def main():
    for sid, (ds, field, title) in DATASETS.items():
        man = load(f"{sid}/manifest.json", {"source": title, "dataset": ds, "months": {}})
        recent = {m.isoformat() for m in months()[-2:]}
        try:
            for m in reversed(months()):
                key = m.isoformat()
                if key in man["months"] and key not in recent:
                    continue
                end = (m.replace(day=28) + dt.timedelta(days=4)).replace(day=1)
                rows, offset = [], 0
                while True:
                    q = {"$where": f"{field} >= '{m}T00:00:00' AND {field} < '{end}T00:00:00'", "$order": ":id", "$limit": PAGE, "$offset": offset}
                    b = get(f"https://www.datos.gov.co/resource/{ds}.json?" + urllib.parse.urlencode(q), timeout=300)
                    chunk = json.loads(b)
                    rows.extend(chunk)
                    if len(chunk) < PAGE:
                        break
                    offset += PAGE
                if not rows:
                    man["months"][key] = {"rows": 0, "fetched": now()}
                    continue
                cols = sorted({k for r in rows for k in r})
                buf = io.StringIO()
                w = csv.DictWriter(buf, fieldnames=cols)
                w.writeheader()
                for r in rows:
                    w.writerow({k: (json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v) for k, v in r.items()})
                f = pathlib.Path("/tmp") / f"{sid}_{key[:7]}_{now()[:10]}.csv.gz"
                with gzip.open(f, "wt", encoding="utf-8") as fh:
                    fh.write(buf.getvalue())
                ok = store_release(f"{sid}-{key[:4]}", f"{title} {key[:4]}", f)
                man["months"][key] = {"rows": len(rows), "fetched": now(), "asset": f.name, "stored": ok}
                f.unlink()
        except Stop:
            pass
        man["last_run"] = now()
        save(f"{sid}/manifest.json", man)
        print(sid, sum(v.get("rows", 0) for v in man["months"].values()), "rows in", len(man["months"]), "months")


if __name__ == "__main__":
    main()
