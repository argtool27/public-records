"""Argentina: the securities regulator's public register of market agents (CNV, Registros Públicos > Agentes):
brokers, settlement agents, advisers, producers, collective-financing platforms; licence number, CUIT/CUIL, type,
person or company, name. Read from the same public endpoint the register's own page uses, 100 rows per request with a
pause. Stored as ar_cnv_agentes.jsonl.gz."""
import gzip, json, pathlib, time, urllib.parse, urllib.request
from common import now, store_release

B = "https://www.cnv.gov.ar/SitioWeb/RegistrosPublicos/"
UA = {"User-Agent": "Mozilla/5.0 (public-records archive; github.com/argtool27/public-records)", "X-Requested-With": "XMLHttpRequest",
      "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8"}
TYPES = ["309", "303", "306", "308", "305", "314", "312", "307", "302", "313", "310"]


def page(tipo, start):
    body = urllib.parse.urlencode({"draw": "1", "start": start, "length": 100, "apellidoRazonSocial": "", "matricula": "", "cuitCuil": "", "tipoAgente": tipo}).encode()
    for i in range(3):
        try:
            return json.loads(urllib.request.urlopen(urllib.request.Request(B + "DataTableAgentes", data=body, headers=UA), timeout=90).read().decode("utf-8", "replace"))
        except Exception as e:
            print("retry", tipo, start, repr(e)[:120])
            if getattr(e, "code", 0) in (403, 429):
                raise
            time.sleep(10 * (i + 1))
    return {}


def main():
    rows = []
    for tipo in TYPES:
        start, tot = 0, 1
        while start < tot and start < 20000:
            j = page(tipo, start)
            tot = j.get("recordsFiltered") or 0
            d = j.get("data") or []
            if not d:
                break
            rows += d
            start += len(d)
            time.sleep(1.5)
        print("ar_cnv type", tipo, start, "of", tot)
    if len(rows) < 500:
        print("ar_cnv: too few rows, not stored", len(rows)); return
    p = pathlib.Path("/tmp/ar_cnv_agentes.jsonl.gz")
    with gzip.open(p, "wt", encoding="utf-8") as fh:
        for r in rows:
            r["fetched"] = now()[:10]
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    print("ar_cnv stored" if store_release("ar_cnv-files", "Argentina: securities-market agents registered with the CNV", p) else "ar_cnv not stored", len(rows))


if __name__ == "__main__":
    main()
