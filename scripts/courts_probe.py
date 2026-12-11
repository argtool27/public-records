"""Manual probe: which court and judgment sources answer from GitHub's servers, and in what shape (JSON, HTML, WordPress).
Prints status, type, size and the first characters of each. Read-only; one request per URL, a second apart."""
import re
import time
import urllib.request

UA = "public-records archive (+https://github.com/argtool27/public-records)"
URLS = """
https://dadosabertos.web.stj.jus.br/api/3/action/package_list
https://comunicaapi.pje.jus.br/api/v1/comunicacao?texto=Banco%20Master&itensPorPagina=5
https://datajud-wiki.cnj.jus.br/api-publica/acesso
https://jurisprudencia.stf.jus.br/pages/search
https://portal.stf.jus.br/processos/listarProcessos.asp?classe=&numeroProcesso=
https://transparencia.stf.jus.br/
https://jurisprudencia.trf4.jus.br/pesquisa/pesquisa.php
https://www.datos.gov.co/api/catalog/v1?q=sentencias&limit=20
https://www.corteconstitucional.gov.co/relatoria/
https://www.corteconstitucional.gov.co/relatoria/2024/T-001-24.htm
https://cortesuprema.gov.co/corte/index.php/relatoria/
https://bj.scjn.gob.mx/
https://bj.scjn.gob.mx/api/v1/bj/busqueda?q=amparo&indice=sentencias_pub&page=1&size=5
https://sjf2.scjn.gob.mx/services/sjftesismicroservice/api/public/tesis?page=0&size=5
https://www.scjn.gob.mx/datos-abiertos
https://juris.pjud.cl/busqueda?Corte_Suprema
https://www.saij.gob.ar/busqueda?o=0&p=5&f=Total%7CTipo+de+Documento%2FJurisprudencia&s=fecha-rango%7CDESC&v=colapsada
https://sjconsulta.csjn.gov.ar/sjconsulta/
https://www.csjn.gov.ar/
https://www.tc.gob.pe/jurisprudencia/
https://jurisprudencia.pj.gob.pe/jurisprudenciaweb/faces/page/inicio.xhtml
https://buscador.corteconstitucional.gob.ec/buscador-externo/principal
https://nexuspj.poder-judicial.go.cr/
https://www.tribunalconstitucional.gob.do/wp-json/wp/v2/media?per_page=1
https://www.poderjudicial.gob.do/wp-json/wp/v2/media?per_page=1
https://poderjudicial.pr/tribunal-supremo/decisiones-del-tribunal-supremo/
https://supremecourt.gov.jm/judgments
https://www.courtofappeal.gov.jm/judgments
https://webopac.ttlawcourts.org/
https://www.belizejudiciary.org/wp-json/wp/v2/media?per_page=1
https://www.barbadoslawcourts.gov.bb/
https://judicial.ky/wp-json/wp/v2/media?per_page=1
https://ccj.org/wp-json/wp/v2/media?per_page=1
https://supremecourt.gov.gy/
https://www.organojudicial.gob.pa/wp-json/wp/v2/media?per_page=1
https://www.cc.gob.gt/wp-json/wp/v2/media?per_page=1
https://www.jurisprudencia.gob.sv/
https://www.poderjudicial.gob.hn/
https://bjn.poderjudicial.gub.uy/BJNPUBLICA/busquedaSimple.seam
https://www.csj.gov.py/jurisprudencia/
https://buscador.tcpbolivia.bo/
http://historico.tsj.gob.ve/decisiones/
https://api.eccourts.org/v1/judgments/list?page=2
https://www.courts.bs/wp-json/wp/v2/media?per_page=1
https://www.tse.jus.br/
https://portal.tcu.gov.br/
https://pesquisa.apps.tcu.gov.br/rest/publico/base/acordao-completo/documentosResumidos?termo=Odebrecht&ordenacao=DTRELEVANCIA%20desc&quantidade=3&inicio=0
https://www.mpf.mp.br/grandes-casos/lava-jato
https://www.gov.br/pf/pt-br/assuntos/noticias
https://www12.senado.leg.br/
https://legis.senado.leg.br/dadosabertos/comissao/lista/colegiados
""".split()

for u in URLS:
    try:
        r = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA, "Accept": "application/json, text/html, */*"}), timeout=40)
        b = r.read(300000)
        t = b.decode("utf-8", "replace")
        print("==", u, r.status, r.headers.get("content-type"), len(b))
        print("   ", re.sub(r"\s+", " ", re.sub(r"<script.*?</script>|<style.*?</style>", " ", t, flags=re.S))[:500])
    except Exception as e:
        print("==", u, "ERROR", str(e)[:200])
    time.sleep(1)
