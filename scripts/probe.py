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


show("PE consultaruc", "https://e-consultaruc.sunat.gob.pe/cl-ti-itmrconsruc/FrameCriterioBusquedaWeb.jsp", raw=1500)
show("PE padrones", "https://www.sunat.gob.pe/descargaPRR/mrc137_padron_reducido.html", r'href="([^"]+)"')
show("PE datos abiertos", "https://www.datosabiertos.gob.pe/api/3/action/package_search?q=sunat%20ruc&rows=20", r'"url": "([^"]+)"')
show("PE datos abiertos 2", "https://www.datosabiertos.gob.pe/search/field_resources%253Afield_format/csv?query=sunat", r'href="(/dataset/[^"]+)"')
show("PE agentes", "https://www.sunat.gob.pe/padronesnotificaciones/", r'href="([^"]+)"')
show("PE ubigeo", "https://www.datosabiertos.gob.pe/api/3/action/package_search?q=ubigeo&rows=5", r'"url": "([^"]+)"')
