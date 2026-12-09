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


show("PA registro", "https://www.registro-publico.gob.pa/", r'href="([^"]*(?:consulta|scripts|busqueda|sociedad)[^"]*)"')
show("PA registro consulta", "https://www.rp.gob.pa/", r'href="([^"]*(?:consulta|busqueda|sociedad)[^"]*)"')
show("PA panamacompra", "https://www.panamacompra.gob.pa/", raw=300)
show("PA gaceta", "https://www.gacetaoficial.gob.pa/", r'href="([^"]*(?:pdf|gaceta)[^"]*)"')
show("SR kkf", "https://www.kkf.sr/", r'href="([^"]*(?:handelsregister|zoek|search|register)[^"]*)"')
show("SR kkf register", "https://www.kkf.sr/handelsregister/", raw=600)
show("SR rechtspraak", "https://rechtspraak.sr/", r'href="([^"]*(?:uitspra|vonnis|sr-uit)[^"]*)"')
show("SR advertentieblad", "https://www.dna.sr/wetgeving/", r'href="([^"]*(?:staatsblad|advertentie)[^"]*)"')
show("MX psm", "https://psm.economia.gob.mx/", raw=600)
show("MX denue api", "https://www.inegi.org.mx/app/descarga/?ti=6", r'href="([^"]*denue[^"]*\.zip)"')
show("MX impi datos", "https://datos.gob.mx/busca/api/3/action/package_search?q=impi%20marcas&rows=5", r'"url": "([^"]+)"')
show("EC supercias portal", "https://www.supercias.gob.ec/portalscvs/", r'href="([^"]*(?:consulta|directorio|ranking|datos)[^"]*)"')
show("EC datos abiertos", "https://www.datosabiertos.gob.ec/api/3/action/package_search?q=companias&rows=10", r'"url": "([^"]+)"')
show("UY impo diario", "https://www.impo.com.uy/diariooficial/", raw=200)
show("UY impo bases do", "https://www.impo.com.uy/bases/diario-oficial", raw=300)
show("PY set ruc", "https://www.set.gov.py/web/portal-institucional/listado-de-ruc-con-sus-equivalencias", r'href="([^"]*ruc[^"]*\.zip)"')
show("CL sii nomina", "https://www.sii.cl/estadisticas/nominas/", r'href="([^"]*\.(?:zip|xlsx|csv)[^"]*)"')
show("CO rues datos", "https://api.us.socrata.com/api/catalog/v1?domains=www.datos.gov.co&q=personas%20juridicas%20camaras%20de%20comercio&limit=8", r'"name":"([^"]+)","id":"([a-z0-9-]{9})"')
show("BR cnpj new", "https://arquivos.receitafederal.gov.br/index.php/s/YggdBLfdninEJX9", r'(dados_abertos_cnpj|href="[^"]*cnpj[^"]*")')
sys.exit(0)
