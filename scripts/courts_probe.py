"""Manual probe (round 12): Mexico (CJF sentencias, SCJN open data on datos.gob.mx, TEPJF), Uruguay BJN, Paraguay CSJ,
Bolivia TSJ, Ecuador CNJ, Nicaragua, Honduras CEDIJ. Read-only."""
import re
import time
import urllib.request

UA = "public-records archive (+https://github.com/argtool27/public-records)"


def g(u, n=500000):
    time.sleep(1.5)
    r = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA, "Accept": "application/json, text/html, */*"}), timeout=60)
    return r.status, r.headers.get("content-type", ""), r.read(n).decode("utf-8", "replace")


for u in ("https://datos.gob.mx/busca/api/3/action/package_search?q=sentencias&rows=15", "https://datos.gob.mx/busca/api/3/action/package_search?q=suprema%20corte&rows=15",
          "https://www.scjn.gob.mx/transparencia/datos-abiertos", "https://sentencias.cjf.gob.mx/", "https://www.te.gob.mx/sentencias/", "https://www.te.gob.mx/buscador/",
          "https://bjn.poderjudicial.gub.uy/", "https://bjn.poderjudicial.gub.uy/BJNPUBLICA/", "https://www.poderjudicial.gub.uy/", "https://catalogodatos.gub.uy/api/3/action/package_search?q=sentencias&rows=10",
          "https://www.csj.gov.py/jurisprudencia/", "https://www.pj.gov.py/contenido/134-jurisprudencia", "https://www.csj.gov.py/", "https://datos.gov.py/api/3/action/package_search?q=judicial&rows=10",
          "https://tsj.bo/", "https://jurisprudencia.tsj.bo/", "https://www.funcionjudicial.gob.ec/", "https://www.cortenacional.gob.ec/cnj/index.php/jurisprudencia",
          "https://www.poderjudicial.gob.ni/", "https://www.poderjudicial.gob.hn/CEDIJ/Paginas/default.aspx", "https://cedij.poderjudicial.gob.hn/",
          "https://www.corteidh.or.cr/", "https://jurisprudencia.corteidh.or.cr/", "https://www.pgr.gob.do/", "https://www.poderjudicial.gob.do/wp-json/wp/v2/posts?per_page=1"):
    try:
        s, ct, t = g(u)
        body = re.sub(r"\s+", " ", re.sub(r"(?s)<script.*?</script>|<style.*?</style>", " ", t))
        print("==", u, s, ct[:28], len(t))
        print("   ", body[:260])
        ls = sorted(set(re.findall(r'href="([^"#]+)"', t)))
        print("    LINKS:", [l for l in ls if re.search(r"pdf|sentenc|resoluc|fallo|jurisprud|wp-json|api|busca|consulta|download|csv|zip", l, re.I)][:20])
    except Exception as e:
        print("==", u, "ERROR", str(e)[:150])
