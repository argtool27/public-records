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



show("CO rues row", "https://www.datos.gov.co/resource/c82u-588k.json?$limit=1&$where=numero_identificacion=%27900473830%27", raw=3000)
show("CO rues cols", "https://www.datos.gov.co/api/views/c82u-588k.json", r'"fieldName" : "([^"]+)"')
show("CO establecimientos", "https://api.us.socrata.com/api/catalog/v1?domains=www.datos.gov.co&q=establecimientos%20comercio%20rues&limit=8", r'"id":"([a-z0-9]{4}-[a-z0-9]{4})","name":"([^"]+)"')
show("CO representantes", "https://api.us.socrata.com/api/catalog/v1?domains=www.datos.gov.co&q=representante%20legal%20camara%20comercio&limit=8", r'"id":"([a-z0-9]{4}-[a-z0-9]{4})","name":"([^"]+)"')
show("CO ciiu", "https://api.us.socrata.com/api/catalog/v1?domains=www.datos.gov.co&q=ciiu%20rev%204&limit=5", r'"id":"([a-z0-9]{4}-[a-z0-9]{4})","name":"([^"]+)"')
show("CO secop proveedores", "https://api.us.socrata.com/api/catalog/v1?domains=www.datos.gov.co&q=proveedores%20registrados%20secop&limit=5", r'"id":"([a-z0-9]{4}-[a-z0-9]{4})","name":"([^"]+)"')
show("PY ocds api2", "https://contrataciones.gov.py/datos/api/v3/doc/", raw=300)
show("PY dncp proveedores2", "https://www.contrataciones.gov.py/buscador/proveedores.html", raw=300)
