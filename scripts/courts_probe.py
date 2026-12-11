"""Manual probe (round 13): Bolivia TSJ Génesis, Inter-American Court of Human Rights judgments, Paraguay CSJ search backend,
Brazil TRF jurisprudence APIs. Read-only."""
import re
import time
import urllib.request

UA = "public-records archive (+https://github.com/argtool27/public-records)"


def g(u, n=500000):
    time.sleep(1.5)
    r = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA, "Accept": "application/json, text/html, */*"}), timeout=60)
    return r.status, r.headers.get("content-type", ""), r.read(n).decode("utf-8", "replace")


for u in ("https://genesis.tsj.bo/jurisprudencia", "http://jurisprudencia.tsj.bo/public/autos_supremos", "https://genesis.tsj.bo/robots.txt",
          "https://jurisprudencia.corteidh.or.cr/", "https://www.corteidh.or.cr/casos_sentencias.cfm", "https://corteidh.or.cr/casos_sentencias.cfm",
          "https://www.csj.gov.py/jurisprudencia/Content/assets/js/app.js", "https://www.csj.gov.py/jurisprudencia/api/", "https://www.csj.gov.py/jurisprudencia/Home/Buscar",
          "https://www.trf1.jus.br/trf1/jurisprudencia", "https://web.trf3.jus.br/base-textual", "https://www.trf5.jus.br/jurisprudencia", "https://jurisprudencia.trf4.jus.br/pesquisa/resultado_pesquisa.php?txtChave=Banco+Master",
          "https://www.cnj.jus.br/sistemas/datajud/api-publica/", "https://www.stf.jus.br/", "https://portal.stf.jus.br/jurisprudencia/", "https://www.stj.jus.br/sites/portalp/Inicio"):
    try:
        s, ct, t = g(u)
        body = re.sub(r"\s+", " ", re.sub(r"(?s)<script.*?</script>|<style.*?</style>", " ", t))
        print("==", u, s, ct[:28], len(t))
        print("   ", body[:260])
        ls = sorted(set(re.findall(r'(?:href|src|action)="([^"#]+)"', t)))
        print("    LINKS:", [l for l in ls if re.search(r"pdf|sentenc|resoluc|fallo|jurisprud|api|busca|search|consulta|\.js$", l, re.I)][:20])
    except Exception as e:
        print("==", u, "ERROR", str(e)[:150])
