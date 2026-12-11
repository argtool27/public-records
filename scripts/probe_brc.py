import json, re, urllib.request
import br_cases as b
t = b.get("https://www.bcb.gov.br/api/conteudo/app/normativos/exibenormativo?p1=Comunicado&p2=45410")
print("BCB", t[:700])
t = b.get("https://www.bcb.gov.br/api/conteudo/app/normativos/exibeoutrasnormas?p1=Comunicado&p2=45410")
print("BCB2", t[:500])
d = json.loads(b.get(b.CAM + "/proposicoes/2350836"))["dados"]; u = d.get("urlInteiroTeor"); print("CAM", u)
raw = b.get(u, raw=True); print(len(raw), raw[:60])
try:
    import pypdf; print("pypdf ok", len(b.pdf_text(u)))
except Exception as e: print("pypdf", repr(e))
h = b.get("https://www.gov.br/cvm/pt-br/search?SearchableText=Americanas")
print("CVM", len(h), re.findall(r'href="([^"]+)"', h)[40:70])
h = b.get("https://www.gov.br/cvm/pt-br/@@search?SearchableText=Americanas&sort_on=Date&sort_order=reverse")
print("CVM2", len(h), [u for u in re.findall(r'href="([^"]+)"', h) if "noticias" in u][:12])
