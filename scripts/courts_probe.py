"""Manual probe (round 8): Bolivia TCP public API responses; URLs named in Ecuador's SACC script. Read-only."""
import json
import re
import time
import urllib.request

UA = "public-records archive (+https://github.com/argtool27/public-records)"
B = "https://buscador.tcpbolivia.bo/api/buscador-resolucion"


def g(u, data=None, n=3000000):
    time.sleep(1.5)
    h = {"User-Agent": UA, "Accept": "application/json, text/plain, */*"}
    if data is not None:
        h["Content-Type"] = "application/json"
        data = json.dumps(data).encode()
    r = urllib.request.urlopen(urllib.request.Request(u, data=data, headers=h), timeout=60)
    return r.read(n).decode("utf-8", "replace")


def show(label, f):
    print("=====", label)
    try:
        print(f()[:1500])
    except Exception as e:
        print("ERROR", str(e)[:200])


show("last", lambda: g(f"{B}/getLastResolutions"))
show("fechas", lambda: g(f"{B}/getFechaResolucion"))
show("list 2026", lambda: g(f"{B}/getListResolucion", {"resolucion": "", "gestion": "2026"}))
show("list 0001/2026", lambda: g(f"{B}/getListResolucion", {"resolucion": "0001", "gestion": "2026"}))
show("list 1/2025", lambda: g(f"{B}/getListResolucion", {"resolucion": "1", "gestion": 2025}))


def ec():
    t = g("https://buscador.corteconstitucional.gob.ec/buscador-externo/main.eeeb764af079805d.js", n=4000000)
    urls = sorted(set(re.findall(r'https?://[a-z0-9.-]+(?::\d+)?/[A-Za-z0-9_/.-]*', t)))
    paths = sorted(set(re.findall(r'["\'`](/?[A-Za-z0-9_-]+/(?:rest|api|buscador|sentencia|causa|documento)[A-Za-z0-9_/.-]*)["\'`]', t)))
    return json.dumps({"urls": [u for u in urls if "corteconstitucional" in u or "gob.ec" in u][:40], "paths": paths[:40]})


show("ecuador", ec)
