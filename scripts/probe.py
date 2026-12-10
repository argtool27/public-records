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



# Caribbean courts and registers; Dominican Republic
show("ECSC judgments", "https://www.eccourts.org/judgments/", r'href="([^"]*judgment[^"]*)"')
show("ECSC judgments2", "https://www.eccourts.org/judgments-list/", r'href="([^"]*)"')
show("ECSC wp api", "https://www.eccourts.org/wp-json/wp/v2/types", raw=1500)
show("JM supreme judgments", "https://supremecourt.gov.jm/content/judgments", r'href="([^"]*(?:judgment|pdf)[^"]*)"')
show("JM court of appeal", "https://www.courtofappeal.gov.jm/judgments", r'href="([^"]*(?:judgment|pdf)[^"]*)"')
show("JM orc companies", "https://www.orcjamaica.com/", r'href="([^"]*(?:search|Search|company|Company)[^"]*)"')
show("TT judiciary", "https://webopac.ttlawcourts.org/", raw=400)
show("TT judgments", "https://www.ttlawcourts.org/index.php/judgments", raw=400)
show("TT companies", "https://rgd.legalaffairs.gov.tt/", r'href="([^"]*(?:search|Search|compan)[^"]*)"')
show("KY judicial", "https://judicial.ky/judgments/", r'href="([^"]*judgment[^"]*)"')
show("BS courts", "https://www.courts.bs/", r'href="([^"]*judgment[^"]*)"')
show("BB judiciary", "https://www.barbadoslawcourts.gov.bb/", r'href="([^"]*judgment[^"]*)"')
show("DO dgii rnc zip", "https://dgii.gov.do/app/WebApps/Consultas/RNC/DGII_RNC.zip", raw=60)
show("DO dgii deudas", "https://www.dgii.gov.do/herramientas/consultas/Deudas%20Firmes/Contribuyentes-responsables-Deuda-firmes.pdf", raw=60)
show("DO dgcp datos", "https://datosabiertos.dgcp.gob.do/", r'href="([^"]*)"')
show("DO dgcp api", "https://datosabiertos.dgcp.gob.do/api-dgcp/v1/proveedores?page=1&limit=2", raw=1500)
show("DO datos.gob.do", "https://datos.gob.do/api/3/action/package_search?q=proveedores&rows=10", r'"name": ?"([^"]+)"')
show("DO datos socios", "https://datos.gob.do/api/3/action/package_search?q=sociedades&rows=10", r'"name": ?"([^"]+)"')
show("DO camara sd", "https://www.camarasantodomingo.do/", r'href="([^"]*(?:consulta|registro|mercantil)[^"]*)"')
show("DO onapi", "https://www.onapi.gob.do/", raw=200)
show("DO tc sentencias", "https://www.tribunalconstitucional.gob.do/consultas/secretar%C3%ADa/sentencias/", r'href="([^"]*sentencia[^"]*)"')
show("DO poder judicial", "https://www.poderjudicial.gob.do/", r'href="([^"]*(?:sentencia|jurisprud|consulta)[^"]*)"')
show("DO gaceta", "https://www.consultoria.gov.do/consulta/", raw=200)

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
