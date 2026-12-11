"""Manual probe (round 5): structure of judgment listings (Jamaica, Puerto Rico, Peru TC, El Salvador, Dominican TC),
and robots.txt of the court sites considered. Read-only."""
import re
import time
import urllib.request

UA = "public-records archive (+https://github.com/argtool27/public-records)"


def g(u, n=800000):
    time.sleep(1.2)
    r = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=60)
    return r.read(n).decode("utf-8", "replace")


def links(u, pat, n=40):
    try:
        t = g(u)
        ls = re.findall(r'<a[^>]+href="([^"#]+)"[^>]*>(.*?)</a>', t, re.S)
        keep = [(h, re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", x)).strip()[:90]) for h, x in ls if re.search(pat, h + x, re.I)]
        print("==", u, len(t), "links kept", len(keep))
        for h, x in keep[:n]:
            print("   ", h[:160], "|", x)
        forms = re.findall(r"<form[^>]*>", t)[:5]
        print("    forms:", forms, "| iframes:", re.findall(r'<iframe[^>]+src="([^"]+)"', t)[:5], "| json-ish:", re.findall(r'["\'](/[^"\']*(?:api|ajax|json|wp-json)[^"\']*)["\']', t)[:8])
    except Exception as e:
        print("==", u, "ERROR", str(e)[:150])


links("https://supremecourt.gov.jm/content/judgments", r"judgment|\.pdf|page=|/content/")
links("https://supremecourt.gov.jm/content/judgments?page=1", r"\.pdf|/content/[a-z0-9-]+-v-|claim|page=", 25)
links("https://poderjudicial.pr/tribunal-supremo/decisiones-del-tribunal-supremo/", r"\.pdf|decision|tspr|20\d\d")
links("https://www.tc.gob.pe/jurisprudencia/", r"\.pdf|jurisprudencia|sentencia|busca")
links("https://www.jurisprudencia.gob.sv/ddj/consulta-de-sentencias-delitos-de-corrupcion/", r"\.pdf|sentencia|corrup|consulta")
links("https://www.tribunalconstitucional.gob.do/consultas/secretar%C3%ADa/sentencias/", r"\.pdf|sentencia|TC/")
for site in ("https://juris.pjud.cl", "https://www.saij.gob.ar", "https://dadosabertos.web.stj.jus.br", "https://www.corteconstitucional.gov.co", "https://pesquisa.apps.tcu.gov.br",
             "https://supremecourt.gov.jm", "https://poderjudicial.pr", "https://www.tc.gob.pe", "https://www.jurisprudencia.gob.sv", "https://www.belizejudiciary.org", "https://judicial.ky", "https://cc.gob.gt"):
    try:
        r = g(site + "/robots.txt", 6000)
        print("## robots", site, "|", re.sub(r"\s+", " ", r)[:400])
    except Exception as e:
        print("## robots", site, "ERROR", str(e)[:80])
