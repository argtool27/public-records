"""Dominican Republic: DGCP open-data API (datosabiertos.dgcp.gob.do/api-dgcp/v1).

Collects the register of state suppliers (RPE: company details, registration in the trade register, contact person and
their position) and every awarded contract (buyer, supplier, value, dates, link to the tender), page by page.
Each endpoint is re-read about once a week; a run that stops part way keeps its place.
"""
import datetime as dt
import gzip
import json
import pathlib

from common import Stop, get, load, now, save, store_release

SID, TITLE = "do_dgcp_api", "Dominican Republic: DGCP open data (state suppliers and contracts)"
BASE = "https://datosabiertos.dgcp.gob.do/api-dgcp/v1/"
ENDPOINTS = ("proveedores", "contratos")
LIMIT = 1000


def collect(ep, man):
    st = man.setdefault(ep, {})
    last = st.get("last_complete")
    if not st.get("page") and last and (dt.datetime.now(dt.timezone.utc) - dt.datetime.fromisoformat(last)).days < 7:
        print(f"{ep}: refreshed within the week"); return
    page = st.get("page") or 1
    if page == 1:
        st["started"] = now()
    part = pathlib.Path(f"/tmp/{SID}_{ep}_{now()[:10]}_p{page}.jsonl.gz")
    n = 0
    with gzip.open(part, "wt", encoding="utf-8") as fh:
        while True:
            try:
                d = json.loads(get(f"{BASE}{ep}?page={page}&limit={LIMIT}", timeout=180))
            except Stop:
                break
            rows = ((d or {}).get("payload") or {}).get("content") or []
            for r in rows:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
            n += len(rows); page += 1
            if len(rows) < LIMIT:
                st["done"] = True
                break
    if n:
        store_release(f"{SID}-files", TITLE, part)
        st.setdefault("parts", []).append({"asset": part.name, "rows": n, "fetched": now()})
    if st.pop("done", False):
        st["last_complete"] = now(); st["page"] = None
        st["current"] = [p["asset"] for p in st["parts"] if p["fetched"] >= st.get("started", "")]
    else:
        st["page"] = page
    st["parts"] = st.get("parts", [])[-300:]
    print(f"{ep}: {n} rows this run, next page {st.get('page')}")


def main():
    man = load(f"{SID}/manifest.json", {"source": TITLE})
    for ep in ENDPOINTS:
        collect(ep, man)
        save(f"{SID}/manifest.json", man)


if __name__ == "__main__":
    main()
