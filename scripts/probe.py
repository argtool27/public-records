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


show("CL sii pj", "https://www.sii.cl/sobre_el_sii/nominapersonasjuridicas.html", r'href="([^"]*\.(?:zip|csv|xlsx|txt)[^"]*)"')
show("CL sii nominas", "https://www.sii.cl/estadisticas/nominas/nominas.htm", r'href="([^"]*)"')
show("CL sii estad", "https://www.sii.cl/sobre_el_sii/estadisticas_de_empresas.html", r'href="([^"]*\.(?:zip|csv|xlsx|txt)[^"]*)"')
show("CL datos sii", "https://datos.gob.cl/api/3/action/package_search?q=servicio%20de%20impuestos%20internos%20empresas&rows=10", r'"url": "([^"]+)"')
show("CL cmf", "https://www.cmfchile.cl/portal/principal/613/w3-propertyvalue-18566.html", raw=200)
show("PE agentes ret", "https://www.sunat.gob.pe/descargaPRR/mrc137_padron_reducido.html", raw=3000)
show("PE padrones2", "https://www.sunat.gob.pe/padronesnotificaciones/padronesAgentes.html", r'href="([^"]+)"')
show("PE descarga", "https://www.sunat.gob.pe/descarga/AgenRet/AgenRet_TXT.zip", raw=5)
show("PE percep", "https://www.sunat.gob.pe/descarga/AgentePercepcion/AgenPercVI_TXT.zip", raw=5)
show("PE buenos", "https://www.sunat.gob.pe/descarga/BueCont/BueCont_TXT.zip", raw=5)
show("PE osce", "https://contratacionesabiertas.osce.gob.pe/api/v1/", raw=400)
show("PE osce datos", "https://bi.seace.gob.pe/pentaho/api/repos/:public:portal:datosabiertos.html/content?userid=public&password=key", r'href="([^"]*\.(?:zip|csv|xlsx)[^"]*)"')
show("AR igj datos", "https://datos.jus.gob.ar/api/3/action/package_search?q=igj&rows=10", r'"url": "([^"]+)"')
show("AR cnv emisoras", "https://www.cnv.gov.ar/SitioWeb/Empresas/Empresas", raw=200)
