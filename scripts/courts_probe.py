"""Manual probe (round 11): Peru OSCE tribunal resolutions, Chile TDLC rulings, Chile Tribunal de Contratación Pública,
Dominican TC and SCJ listings, Panama Supreme Court. Read-only."""
import re
import time
import urllib.request

UA = "public-records archive (+https://github.com/argtool27/public-records)"


def g(u, n=600000):
    time.sleep(1.5)
    r = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA, "Accept": "application/json, text/html, */*"}), timeout=60)
    return r.status, r.headers.get("content-type", ""), r.read(n).decode("utf-8", "replace")


for u in ("https://www.tdlc.cl/wp-json/wp/v2/types", "https://www.tdlc.cl/wp-json/wp/v2/media?mime_type=application/pdf&per_page=2",
          "https://www.tdlc.cl/sentencias/", "https://www.tribunaldecompras.cl/wp-json/wp/v2/posts?per_page=2", "https://www.tribunaldecompras.cl/",
          "https://www.gob.pe/osce", "https://www.gob.pe/institucion/osce/colecciones/", "https://www.gob.pe/busquedas?contenido[]=normas&institucion[]=osce&sheet=1",
          "https://apps.osce.gob.pe/perfilprov-ui/", "https://portal.osce.gob.pe/osce/content/resoluciones-del-tribunal",
          "https://www.tribunalconstitucional.gob.do/consultas/secretar%C3%ADa/sentencias/?anio=2026", "https://www.poderjudicial.gob.do/consultas/sentencias/",
          "https://www.organojudicial.gob.pa/", "https://www.organojudicial.gob.pa/index.php?option=com_content&view=article&id=72",
          "https://www.cij.gov.ar/sentencias", "https://www.csjn.gov.ar/sentencias-acordadas-y-resoluciones/sentencias-de-la-corte-suprema",
          "https://sj.csjn.gov.ar/", "https://www.tsj.gob.ve/", "https://www.pj.gob.pe/wps/wcm/connect/CorteSuprema/s_cortes_suprema_home/as_servicios/as_enlaces_de_interes/as_jurisprudencia_sistematizada/"):
    try:
        s, ct, t = g(u)
        body = re.sub(r"\s+", " ", re.sub(r"(?s)<script.*?</script>|<style.*?</style>", " ", t))
        print("==", u, s, ct[:30], len(t))
        print("   ", body[:300])
        ls = sorted(set(re.findall(r'href="([^"#]+)"', t)))
        print("    LINKS:", [l for l in ls if re.search(r"pdf|sentenc|resoluc|fallo|decis|wp-json|api|busca|consulta|jurisprud", l, re.I)][:25])
    except Exception as e:
        print("==", u, "ERROR", str(e)[:150])
