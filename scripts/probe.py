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


show("PY dnit ruc", "https://www.dnit.gov.py/web/portal-institucional/listado-de-ruc-con-sus-equivalencias", r'href="([^"]*(?:ruc|\.zip)[^"]*)"')
show("PY dnit search", "https://www.dnit.gov.py/web/portal-institucional/search?q=listado%20ruc%20equivalencias", r'href="([^"]*(?:ruc|equival)[^"]*)"')
show("PY dnit docs", "https://www.dnit.gov.py/web/portal-institucional/ruc", r'href="([^"]*(?:ruc|\.zip|equival|listado)[^"]*)"')
show("BR cnpj share", "https://arquivos.receitafederal.gov.br/index.php/s/YggdBLfdninEJX9", raw=500)
show("BR cnpj dados", "https://arquivos.receitafederal.gov.br/dados/cnpj/", r'href="([^"]+)"')
show("BR cnpj root", "https://arquivos.receitafederal.gov.br/", r'href="([^"]+)"')
