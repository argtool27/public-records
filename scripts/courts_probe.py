"""Manual probe (round 6): Puerto Rico year pages, El Salvador corruption judgments form, Peru TC systematised case law,
and the public JSON endpoints that the Ecuador, Costa Rica, Bolivia and Dominican court search pages call. Read-only."""
import re
import time
import urllib.request

UA = "public-records archive (+https://github.com/argtool27/public-records)"


def g(u, n=1500000):
    time.sleep(1.5)
    r = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=60)
    return r.read(n).decode("utf-8", "replace")


def show(label, f):
    print("=====", label)
    try:
        f()
    except Exception as e:
        print("ERROR", str(e)[:200])


def pr():
    t = g("https://poderjudicial.pr/tribunal-supremo/decisiones-del-tribunal-supremo/decisiones-del-tribunal-supremo-2026/")
    pdfs = re.findall(r'<a[^>]+href="([^"]+\.pdf)"[^>]*>(.*?)</a>', t, re.S)
    print(len(pdfs), [(h, re.sub(r"<[^>]+>|\s+", " ", x).strip()[:80]) for h, x in pdfs[:12]])
    i = t.find(".pdf")
    print(re.sub(r"\s+", " ", t[max(0, i - 1500):i + 300]))


def sv():
    t = g("https://www.jurisprudencia.gob.sv/ddj/consulta-de-sentencias-delitos-de-corrupcion/")
    i = t.find("<form method=\"GET\"")
    print(re.sub(r"\s+", " ", t[i:i + 3000]))
    t2 = g("https://www.jurisprudencia.gob.sv/ddj/consulta-de-sentencias-delitos-de-corrupcion/?buscar=1")
    print("rows:", len(re.findall(r"<tr", t2)), re.sub(r"\s+", " ", re.sub(r"(?s)<script.*?</script>", "", t2))[t2.find("<table") if "<table" in t2 else 0:][:1500])


def pe():
    t = g("https://jurisprudencia.sedetc.gob.pe/")
    print(len(t), sorted(set(re.findall(r'(?:href|src|action)="([^"#]+)"', t)))[:60])
    for js in re.findall(r'src="([^"]+\.js[^"]*)"', t)[:6]:
        u = js if js.startswith("http") else "https://jurisprudencia.sedetc.gob.pe/" + js.lstrip("/")
        try:
            s = g(u)
            print("  js", u[:100], sorted(set(re.findall(r'["\'`](/?(?:api|rest|services?)/[A-Za-z0-9_/.-]{3,80})', s)))[:30])
        except Exception as e:
            print("  js", u[:100], "ERROR", str(e)[:80])


def spa(base, page="/"):
    t = g(base + page)
    print(base, len(t), "title:", re.findall(r"<title>(.*?)</title>", t)[:1])
    for js in re.findall(r'src="([^"]+\.js)"', t)[:8]:
        u = js if js.startswith("http") else base.rstrip("/") + "/" + js.lstrip("/")
        try:
            s = g(u, 6000000)
            eps = sorted(set(re.findall(r'["\'`]((?:https?://[a-z0-9.-]+)?/[A-Za-z0-9_-]*(?:api|rest|ws|servicio|buscador|search)[A-Za-z0-9_/.-]{0,80})["\'`]', s)))
            print("  js", u.rsplit("/", 1)[-1][:60], len(s), eps[:40])
        except Exception as e:
            print("  js", u[:100], "ERROR", str(e)[:80])


show("puerto rico", pr)
show("el salvador", sv)
show("peru tc", pe)
show("ecuador cc", lambda: spa("https://buscador.corteconstitucional.gob.ec", "/buscador-externo/principal"))
show("costa rica nexus", lambda: spa("https://nexuspj.poder-judicial.go.cr"))
show("bolivia tcp", lambda: spa("https://buscador.tcpbolivia.bo"))
show("dominican tc", lambda: print(re.findall(r'(?:url|fetch|ajax)\s*[:(]\s*["\']([^"\']+)', g("https://www.tribunalconstitucional.gob.do/consultas/secretar%C3%ADa/sentencias/"))[:20]))
