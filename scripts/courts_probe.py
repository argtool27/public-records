"""Manual probe (round 7): JSON endpoints behind the Ecuador (SACC), Bolivia (TCP) and Costa Rica (Nexus) court search pages.
Reads their published scripts and tries obvious public search calls. Read-only."""
import json
import re
import time
import urllib.request

UA = "public-records archive (+https://github.com/argtool27/public-records)"


def g(u, n=8000000, data=None, ct=None):
    time.sleep(1.5)
    h = {"User-Agent": UA, "Accept": "application/json, text/plain, */*"}
    if ct:
        h["Content-Type"] = ct
    r = urllib.request.urlopen(urllib.request.Request(u, data=data, headers=h), timeout=60)
    return r.status, r.read(n).decode("utf-8", "replace")


def ctx(js, pat, w=160, k=25):
    out = []
    for m in re.finditer(pat, js):
        out.append(re.sub(r"\s+", " ", js[max(0, m.start() - w):m.end() + w]))
        if len(out) >= k:
            break
    return out


def app(base, page):
    s, t = g(base + page)
    bh = re.findall(r'<base href="([^"]+)"', t)
    root = base + (bh[0] if bh else "/")
    print("==", base + page, s, "base", bh)
    for js in re.findall(r'src="([^"]+\.js)"', t):
        if js.startswith("http"):
            u = js
        else:
            u = root.rstrip("/") + "/" + js.lstrip("/")
        try:
            _, j = g(u)
        except Exception as e:
            print("  js", u, "ERROR", str(e)[:80]); continue
        hits = ctx(j, r"(?i)(environment|apiUrl|baseUrl|urlApi|api_url|/api/|/rest/|/ws/)", 120, 30)
        print("  js", u.rsplit("/", 1)[-1], len(j))
        for h in hits:
            print("     ", h[:300])


for base, page in (("https://buscador.corteconstitucional.gob.ec", "/buscador-externo/principal"), ("https://buscador.tcpbolivia.bo", "/"), ("https://nexuspj.poder-judicial.go.cr", "/")):
    try:
        app(base, page)
    except Exception as e:
        print("==", base, "ERROR", str(e)[:120])
