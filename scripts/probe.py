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



import urllib.parse as _up
Q3 = "SELECT ?s ?p ?o WHERE { ?s a <http://datos.cplt.cl/ontologias/infoprobidad/AccionDerecho> . ?s ?p ?o } LIMIT 40"
show("CL sparql accion", "https://datos.cplt.cl/sparql?format=json&query=" + _up.quote(Q3), raw=6000)
# round 15: InfoProbidad shareholding properties
import urllib.parse as _up2
Q4 = "SELECT ?p ?o WHERE { <http://datos.cplt.cl/datos/infoprobidad/accionDerecho_003af77c831740a182529812bcdc68d0> ?p ?o }"
show("CL sparql accion props", "https://datos.cplt.cl/sparql?format=json&query=" + _up2.quote(Q4), raw=4000)
Q5 = "SELECT ?s ?p WHERE { ?s ?p <http://datos.cplt.cl/datos/infoprobidad/accionDerecho_003af77c831740a182529812bcdc68d0> } LIMIT 10"
show("CL sparql accion in", "https://datos.cplt.cl/sparql?format=json&query=" + _up2.quote(Q5), raw=2000)

raise SystemExit(0)  # older rounds below are kept for reference only
# round 14: Paraguay DNCP supplier register (partners, representatives)
for u in ("https://www.contrataciones.gov.py/datos/api/v3/doc/parties?ruc=80000519", "https://www.contrataciones.gov.py/datos/api/v3/doc/proveedores/80000519",
          "https://www.contrataciones.gov.py/datos/api/v3/doc/suppliers/80000519", "https://www.contrataciones.gov.py/proveedores/80000519.html",
          "https://www.contrataciones.gov.py/buscador/proveedores.html?q=80000519", "https://www.contrataciones.gov.py/datos/data/proveedores",
          "https://www.contrataciones.gov.py/datos/api/v3/doc/", "https://datos.dncp.gov.py/"):
    show("PY dncp " + u[33:90], u, raw=900)

# round 13: energy, mining, trade (retry and detail)
import urllib.request as _ur
def show2(name, url, pat=None, raw=0, timeout=60):
    try:
        with _ur.urlopen(_ur.Request(url, headers={"User-Agent": UA}), timeout=timeout) as r:
            t = r.read(900000).decode("utf-8", "replace")
        out = f"OK {name} {len(t)}"
        if pat: out += " :: " + " | ".join(list(dict.fromkeys(re.findall(pat, t)))[:40])[:2500]
        if raw: out += " RAW:: " + re.sub(r"\s+", " ", t[:raw])
        print(out)
    except Exception as e:
        print(f"ERR {name}: {e}")
show2("CO socrata titulos", "https://www.datos.gov.co/api/catalog/v1?limit=15&q=titulos%20mineros", r'"name":"([^"]{5,120})"')
show2("CO socrata titulos ids", "https://www.datos.gov.co/api/catalog/v1?limit=15&q=titulos%20mineros", r'"id":"([a-z0-9]{4}-[a-z0-9]{4})"')
show2("CO socrata hidrocarburos", "https://www.datos.gov.co/api/catalog/v1?limit=15&q=produccion%20hidrocarburos", r'"name":"([^"]{5,120})"')
show2("CO socrata regalias", "https://www.datos.gov.co/api/catalog/v1?limit=15&q=regalias%20mineria", r'"name":"([^"]{5,120})"')
show2("CL dus pkg", "https://datos.gob.cl/api/3/action/package_search?q=DUS+exportaciones&rows=5", r'"url": ?"([^"]+)"')
show2("CL din pkg", "https://datos.gob.cl/api/3/action/package_search?q=DIN+importaciones&rows=5", r'"url": ?"([^"]+)"')
show2("AR energia pozo", "http://datos.energia.gob.ar/api/3/action/package_search?q=produccion%20pozo&rows=10", r'"url": ?"([^"]+\.csv)"', timeout=120)
show2("BR anm http", "http://app.anm.gov.br/dadosabertos/SIGMINE/PROCESSOS_MINERARIOS/", r'href="([^"]+)"', timeout=90)
show2("BR dados anm", "https://dados.gov.br/api/publico/conjuntos-dados?nome=anm", raw=500)
show2("EITI CO", "https://eiti.org/api/v2.0/summary_data/CO2022", raw=1500)
show2("EITI revenue", "https://eiti.org/api/v2.0/revenue?filter[country]=CO&page=1", raw=800)
show2("PY dnit datos", "https://www.dnit.gov.py/web/portal-institucional/datos-abiertos", r'href="([^"]*(?:csv|xlsx|zip|aduan|comercio)[^"]*)"')
show2("EC senae est", "https://www.aduana.gob.ec/", r'href="([^"]*(?:estadist|datos|comercio)[^"]*)"')
show2("PE sunat aduanas", "https://www.sunat.gob.pe/estadisticasestudios/busqueda_exportadores.html", raw=300)
show2("PE ingemmet geocatmin", "https://geocatmin.ingemmet.gob.pe/geocatmin/", raw=300)

# round 12: energy, mining, trade
show("BR anm sigmine", "https://app.anm.gov.br/dadosabertos/SIGMINE/PROCESSOS_MINERARIOS/", r'href="([^"]+\.(?:zip|csv))"')
show("BR anm cfem", "https://app.anm.gov.br/dadosabertos/ARRECADACAO/", r'href="([^"]+\.(?:zip|csv))"')
show("BR anp dados", "https://www.gov.br/anp/pt-br/centrais-de-conteudo/dados-abertos", r'href="([^"]*(?:producao|contrato|poco|distribui)[^"]*)"')
show("AR energia produccion", "http://datos.energia.gob.ar/dataset/produccion-de-petroleo-y-gas-por-pozo", r'href="([^"]+\.(?:csv|zip))"')
show("AR datos energia ckan", "http://datos.energia.gob.ar/api/3/action/package_search?q=produccion+pozo&rows=10", r'"url": ?"([^"]+\.csv)"')
show("CO anm titulos", "https://www.datos.gov.co/api/catalog/v1?limit=10&q=titulos+mineros", r'"name":"([^"]+)","id":"([^"]+)"')
show("CO anh", "https://www.datos.gov.co/api/catalog/v1?limit=10&q=ANH+produccion", r'"name":"([^"]+)","id":"([^"]+)"')
show("PE ingemmet", "https://www.ingemmet.gob.pe/", r'href="([^"]*(?:catastro|datos|descarga)[^"]*)"')
show("EC senae", "https://www.aduana.gob.ec/", r'href="([^"]*(?:datos|estad|abiertos)[^"]*)"')
show("EC datos abiertos", "https://www.datosabiertos.gob.ec/api/3/action/package_search?q=exportaciones&rows=10", r'"url": ?"([^"]+)"')
show("CL aduana datos", "https://datos.gob.cl/api/3/action/package_search?q=aduana+exportaciones&rows=10", r'"url": ?"([^"]+\.(?:csv|zip|xlsx))"')
show("PY aduana", "https://www.aduana.gov.py/", r'href="([^"]*(?:datos|abiertos|estad)[^"]*)"')
show("BR antaq", "https://web3.antaq.gov.br/ea/sense/download.html", r'href="([^"]+\.(?:zip|txt))"')
show("EITI api", "https://eiti.org/api/v2.0/summary_data?page=1", raw=400)

# round 10: ECSC judgment detail (PDF link)
show("ECSC detail", "https://api.eccourts.org/v1/judgments/the-king-v-ransom-frederick", r'(https?://[^"\\s]+\.pdf)', raw=1500)
show("ECSC detail2", "https://api.eccourts.org/v1/judgments/86110", raw=800)
# round 9: InfoProbidad holdings
import urllib.parse as _up
for c in ("csvacciones", "csvderechosacciones", "csvaccionesderechos", "csvsociedades", "csvparticipaciones", "csvbienes", "csvvalores"):
    show("CL cplt " + c, "http://datos.cplt.cl/catalogos/infoprobidad/" + c, raw=500)
Q = "SELECT DISTINCT ?c (COUNT(?s) AS ?n) WHERE {?s a ?c} GROUP BY ?c ORDER BY DESC(?n) LIMIT 60"
show("CL sparql classes", "https://datos.cplt.cl/sparql?format=json&query=" + _up.quote(Q), r'"value": ?"([^"]+)"')
Q2 = "SELECT DISTINCT ?p WHERE {?s ?p ?o . FILTER(CONTAINS(LCASE(STR(?p)), 'accion') || CONTAINS(LCASE(STR(?p)), 'sociedad') || CONTAINS(LCASE(STR(?p)), 'derecho'))} LIMIT 80"
show("CL sparql props", "https://datos.cplt.cl/sparql?format=json&query=" + _up.quote(Q2), r'"value": ?"([^"]+)"')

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
