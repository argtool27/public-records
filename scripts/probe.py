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



# Caribbean courts and registers; Dominican Republic (round 2)
import json as _j
def js_api(name, page, base):
    try:
        with urllib.request.urlopen(urllib.request.Request(page, headers={"User-Agent": UA}), timeout=25) as r:
            t = r.read().decode("utf-8", "replace")
        for src in list(dict.fromkeys(re.findall(r'src=["\']?([^"\' >]+\.js)', t)))[:12]:
            u = src if src.startswith("http") else base + ("" if src.startswith("/") else "/") + src
            show(name + " js " + src[-40:], u, r'["\'`](/?api/[^"\'`]{2,80}|https?://[a-z0-9.-]*api[^"\'`]{0,80})["\'`]')
    except Exception as e:
        print(f"ERR {name}: {e}")
js_api("ECSC", "https://www.eccourts.org/judgments/", "https://www.eccourts.org")
show("JM judgments page", "https://supremecourt.gov.jm/content/judgments", r'href="([^"]*(?:judgment|Judgment|pdf|/content/[a-z0-9-]*v[a-z0-9-]*)[^"]*)"', raw=0)
show("JM judgments search", "https://supremecourt.gov.jm/judgments", r'href="([^"]*)"')
show("DO datos contratos", "https://datos.gob.do/api/3/action/package_search?q=dgcp+contratos&rows=10", r'"url": ?"([^"]+\\.csv)"')
show("DO dgcp api root", "https://datosabiertos.dgcp.gob.do/api-dgcp/v1/", raw=1500)
show("DO dgcp swagger", "https://datosabiertos.dgcp.gob.do/api-dgcp/v1/docs", raw=800)
show("DO dgcp swagger json", "https://datosabiertos.dgcp.gob.do/api-dgcp/v1/docs-json", r'"(/[a-z0-9/_{}-]+)"')
js_api("DO dgcp", "https://datosabiertos.dgcp.gob.do/", "https://datosabiertos.dgcp.gob.do")
show("DO rm consultas", "https://app.registromercantil.do/consultas", raw=1200)
show("DO dgii deudas page", "https://dgii.gov.do/herramientas/consultas/Paginas/Deudas-Firmes.aspx", r'href="([^"]*(?:pdf|xls|Deuda)[^"]*)"')
show("DO dgii consultas", "https://dgii.gov.do/herramientas/consultas/Paginas/default.aspx", r'href="([^"]*(?:Deuda|deuda|RNC|Listado)[^"]*)"')
show("DO datos proveedores", "https://datos.gob.do/api/3/action/package_show?id=proveedores-del-estado", r'"url": ?"([^"]+)"')
show("DO datos inhabilitados", "https://datos.gob.do/api/3/action/package_show?id=proveedores-del-estado-inhabilitados", r'"url": ?"([^"]+)"')
show("JM judgments list", "https://supremecourt.gov.jm/content/judgments", r'href="(/content/[^"]+)"')
show("BS wp api", "https://courts.bs/wp-json/wp/v2/types", raw=600)
show("BS judgments", "https://courts.bs/judgments/", r'href="([^"]*\.pdf)"')
show("KY judicial", "https://judicial.ky/", raw=1200)
show("TT webopac search", "https://webopac.ttlawcourts.org/LibraryJud/Judgments/coa/", raw=600)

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
