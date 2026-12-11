"""Probe 3: text layout of Paraná line-up PDFs and the APPA web retroactive line-up."""
import io, re, html, urllib.request
UA = {"User-Agent": "Mozilla/5.0 (public-records archive; github.com/argtool27/public-records)"}
B = "https://www.portosdoparana.pr.gov.br/sites/portos/arquivos_restritos/files/documento/2026-12/"
def get(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=90) as r:
            return r.status, r.read()
    except Exception as e:
        return str(e)[:120], b""
from pypdf import PdfReader
for f, n in [("LINEUP%2010122026.pdf", 130), ("LINE%20UP%20DE%20GRAN%C3%89IS%20S%C3%93LIDOS%20DE%20IMPORTA%C3%87%C3%83O%20-%2010.12.2026%2018h00min.pdf", 60), ("ATRAC%2010122026.pdf", 40)]:
    s, b = get(B + f); print("== PDF", f, s, len(b))
    if b[:4] == b"%PDF":
        r = PdfReader(io.BytesIO(b)); print("pages", len(r.pages))
        for i, p in enumerate(r.pages[:2]):
            print("--- page", i); print("\n".join(l[:230] for l in p.extract_text().splitlines()[:n]))
u = "http://www.appaweb.appa.pr.gov.br/appaweb/pesquisa.aspx?WCI=relLineUpRetroativo"
s, b = get(u); t = b.decode("latin-1", "replace")
print("== APPA", s, len(b))
for m in re.findall(r"(?i)<(?:input|select|form|option)[^>]*>", t)[:40]: print("   F", m[:170])
x = re.sub(r"(?is)<script.*?</script>|<style.*?</style>", "", t)
rows = re.split(r"(?i)</tr>", x)
print("   rows", len(rows))
k = 0
for r in rows:
    c = [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", c))).strip() for c in re.split(r"(?i)</t[dh]>", r)]
    c = [v for v in c if v]
    if len(c) >= 2:
        print("   R", " | ".join(c)[:330]); k += 1
        if k > 90: break
