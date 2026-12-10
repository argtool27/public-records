"""Check how company and gazette sources publish (manual run)."""
import re
import sys
import urllib.request

UA = "public-records archive (+https://github.com/argtool27/public-records)"


def show(name, url, pat=None, raw=0):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=25) as r:
            t = r.read(900000).decode("utf-8", "replace")
            out = f"OK {name} {r.status} len={len(t)} captcha={bool(re.search(r'(?i)captcha|turnstile|hcaptcha', t))}"
        if pat:
            m = list(dict.fromkeys(str(x)[:160] for x in re.findall(pat, t, re.S | re.I)))
            out += f" n={len(m)} :: " + " | ".join(m[:40])
        if raw:
            out += " RAW:: " + re.sub(r"\s+", " ", t[:raw])
        print(out[:3500])
    except Exception as e:
        print(f"ERR {name}: {type(e).__name__} {str(e)[:160]}")



show("PE osce datos", "https://www.datosabiertos.gob.pe/api/3/action/package_search?q=osce%20proveedores&rows=15", r'"url": "([^"]+)"')
show("PE osce conformacion", "https://www.datosabiertos.gob.pe/api/3/action/package_search?q=conformacion%20juridica&rows=10", r'"url": "([^"]+)"')
show("PE osce portal", "https://bi.seace.gob.pe/pentaho/api/repos/:public:portal:datosabiertoscontratacion.html/content?userid=public&password=key", r'href="([^"]*(?:zip|csv|xlsx)[^"]*)"')
show("PE osce opendata", "https://www.gob.pe/institucion/osce/colecciones/1191-datos-abiertos", r'href="([^"]*)"')
show("ICIJ", "https://offshoreleaks.icij.org/pages/database", r'href="([^"]*(?:zip|csv|download)[^"]*)"')
show("ICIJ zip", "https://offshoreleaks-data.icij.org/offshoreleaks/csv/full-oldb.LATEST.zip", raw=4)
show("MX denue2", "https://www.inegi.org.mx/app/descarga/?ti=6", raw=1500)
