"""Check whether CNV's public company pages answer automated requests (manual run)."""
import re
import sys
import urllib.request

UA = "public-records archive (+https://github.com/argtool27/public-records)"


def show(name, url, pat=None, raw=0):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=40) as r:
            t = r.read(900000).decode("utf-8", "replace")
            out = f"OK {name} {r.status} len={len(t)}"
        if pat:
            m = list(dict.fromkeys(str(x)[:200] for x in re.findall(pat, t, re.S | re.I)))
            out += f" n={len(m)} :: " + " | ".join(m[:40])
        if raw:
            out += " RAW:: " + re.sub(r"\s+", " ", t[:raw])
        print(out[:4000])
    except Exception as e:
        print(f"ERR {name}: {type(e).__name__} {str(e)[:200]}")


show("cnv empresa", "https://www.cnv.gov.ar/SitioWeb/Empresas/Empresa/30546689979", r'(href="[^"]*(?:aif2|publicview|HechosRelevantes|Hecho)[^"]*"|/SitioWeb/Empresas/[A-Za-z]+/[^"\s]{0,80})')
show("cnv hechos", "https://www.cnv.gov.ar/SitioWeb/Empresas/Empresa/30546689979?fdesde=01/11/2026&fhasta=09/12/2026#hechos", r'(publicview/[0-9a-f-]{36})')
show("aif2 viewer", "https://aif2.cnv.gov.ar/presentations/publicview/ab50ac0b-d61f-4536-9eae-7195f8ff44bb", raw=600)
show("aif2 js", "https://aif2.cnv.gov.ar/", r'(src="[^"]+\.js"|/api/[A-Za-z/]+)')
sys.exit(0)
