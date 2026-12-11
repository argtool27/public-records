"""Manual probe (round 10): other Colombian court datasets on datos.gov.co (Supreme Court, Council of State, Superior
Judiciary Council), and the Dominican Constitutional Tribunal's judgment search. Read-only."""
import json
import urllib.parse
import re
import time
import urllib.request

UA = "public-records archive (+https://github.com/argtool27/public-records)"


def g(u, n=400000):
    time.sleep(1.5)
    r = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA, "Accept": "application/json, */*"}), timeout=60)
    return r.read(n).decode("utf-8", "replace")


for q in ("sentencias corte suprema", "consejo de estado providencias", "providencias", "fallos tutela", "procesos judiciales rama judicial", "sentencias"):
    try:
        j = json.loads(g(f"https://www.datos.gov.co/api/catalog/v1?q={urllib.parse.quote(q)}&limit=25&only=datasets"))
        print("==", q, j.get("resultSetSize"))
        for r in j.get("results", []):
            x = r["resource"]
            print("   ", x["id"], "|", x["name"][:90], "|", (x.get("attribution") or "")[:40], "| rows", (x.get("columns_name") or [])[:8], "| updated", (x.get("updatedAt") or "")[:10])
    except Exception as e:
        print("==", q, "ERROR", str(e)[:120])
import urllib.parse
for u in ("https://www.tribunalconstitucional.gob.do/consultas/secretar%C3%ADa/sentencias/", "https://www.tribunalconstitucional.gob.do/wp-json/wp/v2/posts?per_page=1", "https://www.tribunalconstitucional.gob.do/api/sentencias?anio=2026"):
    try:
        t = g(u)
        print("==", u, len(t), re.findall(r'(?:data-url|action|src)="([^"]+)"', t)[:15], [l for l in re.findall(r'href="([^"]+)"', t) if "sentencia" in l.lower() or ".pdf" in l.lower()][:15])
    except Exception as e:
        print("==", u, "ERROR", str(e)[:120])
