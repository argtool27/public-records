"""Probe: Panama Maritime Authority (AMP) datasets on datosabiertos.gob.pa, and what each resource holds."""
import json, urllib.parse, urllib.request
UA = "Mozilla/5.0 (public-records archive; github.com/argtool27/public-records)"
def get(u):
    return json.loads(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=60).read())
base = "https://www.datosabiertos.gob.pa"
res = get(base + "/api/3/action/package_search?" + urllib.parse.urlencode({"fq": "organization:autoridad-maritima-de-panama-amp", "rows": 200}))["result"]
print(res["count"], "datasets")
for p in res["results"]:
    print("##", p["title"], "|", p["name"], "|", (p.get("notes") or "")[:160].replace("\n", " "))
    for r in p.get("resources", []):
        print("   -", r.get("format"), r.get("name", "")[:80], r.get("url"))
