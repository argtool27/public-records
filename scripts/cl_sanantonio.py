"""Chile, Port of San Antonio: the port community system's public data (the same public endpoints its "Planificación
Naviera" page reads): port-usage requests (vessel, IMO, flag, shipping agency, shipping line, service, terminal, berth,
previous and next port, ETA/ETD, operations), plus its registers of companies (exporters, importers, agents; RUT,
address, category) and ships. Stored as JSON (gzip) in the release cl_sanantonio-files."""
import datetime, gzip, json, pathlib, time, urllib.parse, urllib.request
from common import now, store_release

B = "https://eps-hmi.pcspuertosanantonio.cl"
UA = {"User-Agent": "Mozilla/5.0 (public-records archive; github.com/argtool27/public-records)", "Accept": "application/json"}
TAG, TITLE = "cl_sanantonio-files", "Chile: Port of San Antonio port-usage requests, companies and ships (public port community system)"


def get(path):
    for i in range(3):
        try:
            time.sleep(1.5)
            return json.loads(urllib.request.urlopen(urllib.request.Request(B + path, headers=UA), timeout=180).read().decode("utf-8", "replace"))
        except Exception as e:
            print("cl_sai retry", path[:90], repr(e)[:120])
            if getattr(e, "code", 0) in (401, 403, 429):
                raise
            time.sleep(10 * (i + 1))
    return None


def put(name, obj):
    p = pathlib.Path("/tmp") / name
    with gzip.open(p, "wt", encoding="utf-8") as fh:
        json.dump(obj, fh, ensure_ascii=False)
    n = len(obj) if isinstance(obj, list) else len(obj.get("content", obj)) if isinstance(obj, dict) else 0
    print("cl_sai", name, n, "stored" if store_release(TAG, TITLE, p) else "not stored")


def main():
    for name, path in (("companies", "/mantenedores/public/companies/v1/all"), ("ships", "/mantenedores/public/ships/v1/all"), ("terminals", "/mantenedores/public/terminals/v1/all"),
                       ("berths", "/mantenedores/public/berth-sites/v1/all"), ("service_types", "/mantenedores/public/service-type/v1/active")):
        d = get(path)
        if d:
            put(f"cl_sanantonio_{name}.json.gz", d)
    cur = get("/shipment/public/port-usage-request/v1/all?" + "&".join(f"statusSup={i}" for i in range(1, 11)))
    if cur:
        put(f"cl_sanantonio_requests_current_{now()[:10]}.json.gz", cur)
    today = datetime.date.today()
    y = today.year
    seen = 0
    while y >= 2019:
        for q in (4, 3, 2, 1):
            a = datetime.date(y, 3 * q - 2, 1)
            b = (datetime.date(y + (q == 4), (3 * q) % 12 + 1, 1) - datetime.timedelta(days=1))
            if a > today + datetime.timedelta(days=60):
                continue
            rows = []
            for act in ("F", "A", "P", "E", "D"):
                d = get("/shipment/public/list/by-activity-type-and-dates?" + urllib.parse.urlencode({"activityType": act, "startDate": f"{a}T00:00:00.000Z", "endDate": f"{b}T23:59:59.999Z", "sort": "id,DESC"}))
                d = d if isinstance(d, list) else (d or {}).get("content") or []
                for r in d:
                    r["_activityType"] = act
                rows += d
            print("cl_sai period", a, b, len(rows))
            if rows:
                put(f"cl_sanantonio_requests_{a}_{b}.json.gz", rows); seen += 1
        if y < today.year and not seen:
            break
        y -= 1


if __name__ == "__main__":
    main()
