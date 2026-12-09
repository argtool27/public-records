"""Check how planned sources publish their data (manual run)."""
import re
import sys
import urllib.request

UA = "public-records archive (+https://github.com/argtool27/public-records)"


def show(name, url, pat=None, raw=0):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=40) as r:
            t = r.read(900000).decode("utf-8", "replace")
            out = f"OK {name} {r.status} len={len(t)}"
        if pat:
            m = list(dict.fromkeys(str(x)[:180] for x in re.findall(pat, t, re.S | re.I)))
            out += f" n={len(m)} :: " + " | ".join(m[:45])
        if raw:
            out += " RAW:: " + re.sub(r"\s+", " ", t[:raw])
        print(out[:4500])
    except Exception as e:
        print(f"ERR {name}: {type(e).__name__} {str(e)[:200]}")


show("CL probidad datos", "https://www.infoprobidad.cl/DatosAbiertos/DatosAbiertos", r'((?:href|src|url|action)\s*[=:]\s*["\'][^"\']{3,160}["\']|/[A-Za-z]+/[A-Za-z]+\?[^"\'\s]{0,80})')
show("BR cnpj a", "https://arquivos.receitafederal.gov.br/dados/cnpj/", r'href="([^"]+)"')
show("BR cnpj b", "https://dadosabertos.rfb.gov.br/CNPJ/", r'href="([^"]+)"')
show("BR cnpj c", "https://arquivos.receitafederal.gov.br/cnpj/dados_abertos_cnpj/", r'href="([^"]+)"')
show("BR senado api", "https://legis.senado.leg.br/dadosabertos/comissao/agenda/20261201/20261209", raw=400)
show("BR camara orgaos eventos", "https://dadosabertos.camara.leg.br/api/v2/eventos?dataInicio=2026-12-01&itens=2", raw=300)
show("UY impo diario", "https://www.impo.com.uy/diariooficial/", r'href="([^"]+)"')
show("UY impo bases", "https://www.impo.com.uy/bases/", r'href="([^"]+)"')
show("GY petroleum js", "https://petroleum.gov.gy/", r'(src="[^"]+\.js"|/api/[^"\' ]{0,100}|wp-json[^"\' ]{0,80})')
show("GY wp api", "https://petroleum.gov.gy/wp-json/wp/v2/media?per_page=5&mime_type=application/pdf", raw=600)
show("CO catalog declaraciones", "https://api.us.socrata.com/api/catalog/v1?domains=www.datos.gov.co&q=conflictos%20de%20interes&limit=10", r'"name":"([^"]+)"|"id":"([a-z0-9]{4}-[a-z0-9]{4})"')
show("CO catalog ley2013", "https://api.us.socrata.com/api/catalog/v1?domains=www.datos.gov.co&q=ley%202013&limit=10", r'"name":"([^"]+)"|"id":"([a-z0-9]{4}-[a-z0-9]{4})"')
show("PE ckan visitas", "https://www.datosabiertos.gob.pe/api/3/action/package_search?q=visitas&rows=10", r'"name": "([^"]+)"|"url": "([^"]+)"')
show("MX dof day", "https://dof.gob.mx/index_111.php?year=2026&month=12&day=08", r'nota_detalle\.php\?codigo=(\d+)')
show("MX dof day2", "https://dof.gob.mx/index.php?year=2026&month=12&day=08", r'nota_detalle\.php\?codigo=(\d+)')
show("MX comprasmx", "https://comprasmx.buengobierno.gob.mx/", raw=300)
show("HN oncae ocds", "https://data.open-contracting.org/en/search/?q=honduras", r'href="([^"]*honduras[^"]*)"')
show("CL camara", "https://opendata.camara.cl/camaradiputados/WServices/WSLegislativo.asmx", raw=300)
sys.exit(0)
