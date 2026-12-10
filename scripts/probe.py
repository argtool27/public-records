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



show("PY dnit home", "https://www.dnit.gov.py/", r'href="([^"]*(?:ruc|RUC|consulta|Consulta)[^"]*)"')
show("PY dnit servicios", "https://www.dnit.gov.py/web/portal-institucional/servicios", r'href="([^"]*(?:ruc|consulta)[^"]*)"')
show("VE armando wp", "https://armando.info/wp-json/wp/v2/posts?per_page=2", raw=600)
show("VE armando sitemap", "https://armando.info/sitemap.xml", r'<loc>([^<]+)</loc>')
show("VE armando robots", "https://armando.info/robots.txt", raw=800)
show("VE armando home", "https://armando.info/", r'href="(https://armando.info/[^"]+)"')
show("BR mpf lavajato", "https://www.mpf.mp.br/grandes-casos/lava-jato", r'href="([^"]*)"')
show("BR stf master", "https://portal.stf.jus.br/noticias/listarNoticias.asp?pesquisa=master", raw=300)
show("BZ registry", "https://www.belizecompaniesregistry.gov.bz/", r'href="([^"]*)"')
show("BZ gazette", "https://www.belizelaw.org/web/e_gazette/", r'href="([^"]*)"')
show("SV comprasal", "https://www.comprasal.gob.sv/", raw=300)
show("SV datos", "https://www.transparencia.gob.sv/", raw=300)
show("SV cnr", "https://www.e.cnr.gob.sv/", raw=300)
