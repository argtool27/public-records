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
LIMIT = 100  # the API answers HTTP 500 to pages of 1,000
DROP = {"telefono_comercial", "celular_comercial", "correo_comercial", "telefono_contacto", "celular_contacto", "correo_contacto"}  # phone numbers and emails are not kept
import time


def collect(ep, man):
    st = man.setdefault(ep, {})
    last = st.get("last_complete")
    if not st.get("page") and last and (dt.datetime.now(dt.timezone.utc) - dt.datetime.fromisoformat(last)).days < 7:
        print(f"{ep}: refreshed within the week"); return
    page = st.get("page") or 1
    if page == 1:
        st["started"] = now()
    part = pathlib.Path(f"/tmp/{SID}_{ep}_{now()[:10]}_p{page}.jsonl.gz")
    n, rows_full = 0, False
    with gzip.open(part, "wt", encoding="utf-8") as fh:
      try:
        while True:
            lim = st.setdefault("limit", LIMIT)  # pages are numbered for one page size: keep it until the read is complete
            d = None
            for attempt in range(3):
                try:
                    d = json.loads(get(f"{BASE}{ep}?page={page}&limit={lim}", timeout=180))
                    break
                except Stop:
                    raise
                except Exception as e:
                    print(f"{ep} page {page}: {e}"); time.sleep(15 * (attempt + 1))
            if d is None and lim > 1:   # the API answers 500 to a page holding a record it cannot serialise: read that page record by record
                rows, bad = [], []
                for sub in range((page - 1) * lim + 1, page * lim + 1):
                    try:
                        one = json.loads(get(f"{BASE}{ep}?page={sub}&limit=1", timeout=180))
                        rows += ((one or {}).get("payload") or {}).get("content") or []
                    except Stop:
                        raise
                    except Exception:
                        bad.append(sub)
                print(f"{ep} page {page}: read one by one, {len(rows)} rows, {len(bad)} records the API cannot serve: {bad[:20]}")
                st["skipped"] = (st.get("skipped") or []) + [{"page": page, "limit": lim, "records": bad, "when": now()}]
                st["skipped"] = st["skipped"][-50:]
                d = {"payload": {"content": rows}}
                if len(rows) + len(bad) >= lim:
                    rows_full = True
            if d is None:
                break  # keep the place; the next run carries on from this page
            rows = ((d or {}).get("payload") or {}).get("content") or []
            for r in rows:
                fh.write(json.dumps({k: v for k, v in r.items() if k not in DROP}, ensure_ascii=False) + "\n")
            n += len(rows); page += 1
            if len(rows) < lim and not rows_full:
                st["done"] = True
                break
            rows_full = False
      except Stop:
        pass
    if n:
        store_release(f"{SID}-files", TITLE, part)
        st.setdefault("parts", []).append({"asset": part.name, "rows": n, "fetched": now()})
    if st.pop("done", False):
        st["last_complete"] = now(); st["page"] = None; st.pop("limit", None)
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
