import json, re, urllib.request, io
UA = {"User-Agent": "Mozilla/5.0 (public-records archive; github.com/argtool27/public-records)", "Accept": "*/*"}
def g(u, raw=False):
    try:
        r = urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=25); b = r.read(); print("  ->", r.status, r.headers.get("content-type"), len(b), r.geturl()[:120]); return b if raw else b.decode("utf-8", "replace")
    except Exception as e:
        print("  -> ERR", repr(e)[:200]); return b"" if raw else ""
for u in ("https://www.bcb.gov.br/api/conteudo/app/normativos/exibenormativo?p1=Comunicado&p2=45410", "https://www.bcb.gov.br/api/conteudo/app/normativos/exibeoutrasnormas?p1=COMUNICADO&p2=45410", "https://www.bcb.gov.br/api/conteudo/app/normativos/exibenormativo?p1=Ato%20do%20Presidente&p2=1380"):
    print("BCB", u); print(g(u)[:600])
d = json.loads(g("https://dadosabertos.camara.leg.br/api/v2/proposicoes/2350836"))["dados"]; u = d.get("urlInteiroTeor"); print("CAM", u)
raw = g(u, raw=True); print(raw[:40])
try:
    import pypdf; print("pypdf pages", len(pypdf.PdfReader(io.BytesIO(raw)).pages))
except Exception as e: print("pypdf", repr(e)[:200])
for u in ("https://www.gov.br/cvm/pt-br/search?SearchableText=Americanas", "https://conteudo.cvm.gov.br/decisoes/index.html", "https://www.gov.br/cvm/pt-br/assuntos/noticias"):
    print("CVM", u); h = g(u); print([x for x in re.findall(r'href="([^"]+)"', h) if "noticia" in x or "decis" in x][:8])
