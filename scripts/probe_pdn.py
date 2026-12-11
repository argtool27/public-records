"""Probe: find the API endpoints the Plataforma Digital Nacional front end calls (sanctioned servants and contractors, S3)."""
import re
import urllib.request

UA = "Mozilla/5.0 (public-records archive; github.com/argtool27/public-records)"
BASE = "https://www.plataformadigitalnacional.org"


def get(u):
    return urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=60).read().decode("utf-8", "replace")


page = get(BASE + "/sancionados")
for js in sorted(set(re.findall(r'src="(/static/js/[^"]+\.js)"', page))):
    t = get(BASE + js)
    print("==", js, len(t))
    for m in sorted(set(re.findall(r'https?://[a-z0-9.-]*plataformadigitalnacional\.org[^"\'` )]{0,120}', t))):
        print("URL", m)
    for m in sorted(set(re.findall(r'["`\'](/(?:api|s3|s2|s1|s6|v1|v2)/[^"`\' ]{0,100})["`\']', t))):
        print("PATH", m)
    for m in sorted(set(re.findall(r'(?:baseURL|apiUrl|API_URL|REACT_APP_[A-Z_]+)\s*[:=]\s*["\'][^"\']{0,120}["\']', t))):
        print("CFG", m)
    for m in sorted(set(re.findall(r'[a-z0-9_/.-]{0,60}(?:sancionad|servidores_publicos|particulares|inhabilit)[a-z0-9_/.-]{0,60}', t)))[:60]:
        print("WORD", m)
# also try the open data page
try:
    t = get("https://plataformadigitalnacional.org/datos-abiertos")
    print("== datos-abiertos", len(t))
    for m in sorted(set(re.findall(r'href="([^"]+)"', t))):
        print("HREF", m)
except Exception as e:
    print("datos-abiertos", e)
