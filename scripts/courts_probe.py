"""Manual probe (round 3): Banco Master and Lava Jato sources, Jamaica judgments listing, CourtListener anonymous search. Read-only."""
import json
import re
import time
import urllib.parse
import urllib.request

UA = "public-records archive (+https://github.com/argtool27/public-records)"


def g(u, n=500000, accept="application/json, text/html, */*"):
    time.sleep(1.2)
    r = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA, "Accept": accept}), timeout=60)
    return r.status, r.headers.get("content-type"), r.read(n).decode("utf-8", "replace")


def show(u, chars=700, links=None, **kw):
    try:
        s, ct, t = g(u, **kw)
        body = re.sub(r"\s+", " ", re.sub(r"(?s)<script.*?</script>|<style.*?</style>", " ", t))
        print("==", u, s, ct, len(t))
        print("   ", body[:chars])
        if links:
            ls = sorted(set(re.findall(r'(?:href|src)="([^"#]+)"', t)))
            print("    LINKS:", [l for l in ls if re.search(links, l, re.I)][:60])
    except Exception as e:
        print("==", u, "ERROR", str(e)[:200])


S = "https://legis.senado.leg.br/dadosabertos"
_, _, cols = g(f"{S}/comissao/lista/colegiados", 3000000)
for m in re.finditer(r'\{"Codigo":"(\d+)","Sigla":"([^"]+)","Nome":"([^"]+)"', cols):
    if re.search(r"INSS|Crime Organizado|Master|Banco", m.group(3), re.I):
        print("SENATE COMMITTEE", m.groups())
        code = m.group(1)
        for path in (f"/comissao/{code}", f"/comissao/{code}/documentos", f"/comissao/agenda/20260101/20261231?colegiado={m.group(2)}",
                     f"/processo?colegiado={m.group(2)}", f"/comissao/{code}/requerimentos"):
            show(S + path, 500)
show(f"{S}/processo?termo=Banco%20Master", 800)
show("https://www.gov.br/pf/pt-br/++api++/@search?SearchableText=Compliance%20Zero&b_size=5", 900)
show("https://noticias.stf.jus.br/?s=Banco+Master", 600, links=r"master|postsnoticias")
show("https://noticias.stf.jus.br/wp-json/wp/v2/posts?search=Banco%20Master&per_page=3", 1200)
show("https://www.mpf.mp.br/grandes-casos/caso-lava-jato", 500, links=r"lava|acordo|denunc")
show("https://www.mpf.mp.br/++api++/@search?SearchableText=Lava%20Jato%20acordo%20colabora%C3%A7%C3%A3o&b_size=3", 600)
show("https://www.gov.br/bcb/pt-br/++api++/@search?SearchableText=Banco%20Master&b_size=3", 600)
show("https://supremecourt.gov.jm/content/judgments?page=1", 400, links=r"/content/|\.pdf")
show("https://www.courtlistener.com/api/rest/v4/search/?type=d&case_name=%22Banco%20Master%22", 900)
show("https://www.justice.gov/criminal/criminal-fraud/case/file/920101/dl", 200)
show("https://www.saij.gob.ar/busqueda?o=0&p=1&f=Total%7CTipo+de+Documento%2FJurisprudencia%2FFallo&s=fecha-rango%7CDESC&v=colapsada", 3000)
