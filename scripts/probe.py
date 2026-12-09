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


show("BR cnpj new", "https://arquivos.receitafederal.gov.br/dados/cnpj/dados_abertos_cnpj/", r'href="([^"]+)"')
show("BR cnpj old", "https://dadosabertos.rfb.gov.br/CNPJ/", r'href="([^"]+)"')
show("BR cnpj portal", "https://dados.gov.br/api/publico/conjuntos-dados/cadastro-nacional-da-pessoa-juridica---cnpj", raw=1500)
show("CO socrata rues", "https://api.us.socrata.com/api/catalog/v1?domains=www.datos.gov.co&q=personas%20juridicas%20camara%20de%20comercio&limit=10", r'"id":"([a-z0-9]{4}-[a-z0-9]{4})","name":"([^"]+)"')
show("CO c82u", "https://www.datos.gov.co/resource/c82u-588k.json?$limit=2", raw=1200)
show("CL res", "https://datos.gob.cl/api/3/action/package_search?q=empresas%20y%20sociedades&rows=10", r'"url": "([^"]+\.(?:csv|xlsx|zip))"')
show("CL res2", "https://datos.gob.cl/api/3/action/package_search?q=registro%20de%20empresas&rows=10", r'"name": "([^"]+)"')
show("MX denue page", "https://www.inegi.org.mx/app/descarga/?ti=6", r'((?:https?:)?[^"\' ]*denue[^"\' ]*\.zip)')
show("MX denue zip", "https://www.inegi.org.mx/contenidos/masiva/denue/denue_00_csv.zip", raw=10)
show("PY set ruc", "https://www.set.gov.py/web/portal-institucional/listado-de-ruc-con-sus-equivalencias", r'((?:https?:)?[^"\' ]*ruc\d[^"\' ]*\.zip)')
show("PY ruc0", "https://www.set.gov.py/rest/contents/download/collaboration/sites/PARAGUAY-SET/documents/informes-periodicos/ruc/ruc0.zip", raw=10)
show("UY catalogo", "https://catalogodatos.gub.uy/api/3/action/package_search?q=empresas&rows=15", r'"title": "([^"]+)"')
show("UY catalogo2", "https://catalogodatos.gub.uy/api/3/action/package_search?q=sociedades&rows=15", r'"url": "([^"]+\.(?:csv|zip|xlsx))"')
show("AR afip padron", "https://www.afip.gob.ar/genericos/cInscripcion/archivoCompleto.asp", r'href="([^"]+\.zip)"')
show("AR datos sociedades", "https://datos.gob.ar/api/3/action/package_search?q=sociedades&rows=10", r'"url": "([^"]+\.(?:csv|zip))"')
show("EC ranking", "https://appscvsmovil.supercias.gob.ec/ranking/reporte.html", raw=1500)
show("EC dir", "https://mercadodevalores.supercias.gob.ec/reportes/directorioCompanias.jsf", raw=800)
show("GT guatecompras", "https://datos.minfin.gob.gt/api/3/action/package_search?q=proveedores&rows=5", r'"url": "([^"]+)"')
show("CR datos", "https://datosabiertos.gob.go.cr/api/3/action/package_search?q=sociedades&rows=5", r'"url": "([^"]+)"')
show("HN oncae", "https://datosabiertos.oncae.gob.hn/", raw=300)
show("BO", "https://www.datos.gob.bo/api/3/action/package_search?q=empresas&rows=5", r'"url": "([^"]+)"')
