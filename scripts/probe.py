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



# round 7: Peru and Chile people sources
show("PE datosabiertos ckan", "https://www.datosabiertos.gob.pe/api/3/action/package_search?q=conformacion&rows=20", r'"title": ?"([^"]+)"')
show("PE datosabiertos rnp", "https://www.datosabiertos.gob.pe/api/3/action/package_search?q=proveedores+RNP&rows=20", r'"title": ?"([^"]+)"')
show("PE osce conosce", "https://bi.seace.gob.pe/pentaho/api/repos/:public:portal:datosabiertoscontrataciones.html/content", r'href="([^"]*(?:xlsx|csv|zip)[^"]*)"')
show("PE osce datos", "https://www.gob.pe/institucion/osce/informes-publicaciones", raw=300)
show("PE contrataciones abiertas", "https://contratacionesabiertas.osce.gob.pe/descargas", r'href="([^"]*)"')
show("PE smv", "https://www.smv.gob.pe/", r'href="([^"]*(?:Directorio|directorio|Datos|datos)[^"]*)"')
show("CL cmf", "https://www.cmfchile.cl/portal/principal/613/w3-channel.html", r'href="([^"]*(?:datos|Datos|directores|abiertos)[^"]*)"')
show("CL cmf api", "https://api.cmfchile.cl/", raw=400)
show("CL datos cmf", "https://datos.gob.cl/api/3/action/package_search?q=directores&rows=20", r'"title": ?"([^"]+)"')
show("CL datos sociedades", "https://datos.gob.cl/api/3/action/package_search?q=socios&rows=20", r'"title": ?"([^"]+)"')

CK = "https://catalogodatos.gub.uy/api/3/action/package_search?rows=20&q="
for q in ("rupe", "empresas", "sociedades", "personas juridicas", "contribuyentes", "beneficiarios"):
    show(f"UY ckan {q}", CK + q.replace(" ", "+"), r'"name": ?"([^"]+)"')
show("UY rupe dataset", "https://catalogodatos.gub.uy/api/3/action/package_show?id=26f9e1b9-1bef-4900-8815-3003c7d62367", r'"url": ?"([^"]+\.csv)"')
show("BR cvm fre", "https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/FRE/DADOS/", r'href="([^"]+\.zip)"')
show("BR tse cdn", "https://cdn.tse.jus.br/estatistica/sead/odsele/bem_candidato/", raw=200)
show("CL servel datos", "https://www.servel.cl/centro-de-datos/", r'href="([^"]*(?:aporte|gasto|ingreso|xlsx|csv)[^"]*)"')
show("CL servel aportes", "https://repodocgastoelectoral.blob.core.windows.net/", raw=300)
DG = "https://www.datos.gov.co/api/catalog/v1?limit=20&q="
for q in ("cuentas claras", "financiacion campanas", "aportes campana", "ingresos campana"):
    show(f"CO socrata {q}", DG + q.replace(" ", "+"), r'"name":"([^"]+)","id":"([^"]+)"')
show("PE claridad", "https://claridad.onpe.gob.pe/", raw=400)
show("MX ine fisc", "https://fiscalizacion.ine.mx/", r'href="([^"]*(?:datos|abiertos|csv|xlsx)[^"]*)"')
show("AR cne aportes", "https://aportantes.electoral.gob.ar/", raw=300)
show("GT tse financiamiento", "https://www.tse.org.gt/", r'href="([^"]*(?:financ|partido)[^"]*)"')
show("CR tse financiamiento", "https://www.tse.go.cr/financiamiento.htm", r'href="([^"]*(?:xls|csv|contribu)[^"]*)"')
show("PA te", "https://www.tribunal-electoral.gob.pa/", r'href="([^"]*(?:financ|donac|transparencia)[^"]*)"')
show("HN unidad financiamiento", "https://www.utpcl.hn/", raw=300)
show("SV tse", "https://www.tse.gob.sv/", r'href="([^"]*(?:financ|transpar)[^"]*)"')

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
