"""Probe: Paraná ports (Paranaguá) public line-up PDFs - reachability, listing pages, text layout."""
import io, re, urllib.request
UA = {"User-Agent": "Mozilla/5.0 (public-records archive; github.com/argtool27/public-records)"}
B = "https://www.portosdoparana.pr.gov.br"
def get(u, n=None):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60) as r:
            return r.status, r.read(n) if n else r.read()
    except Exception as e:
        return str(e)[:120], b""
for u in [B + "/", B + "/Operacional", B + "/Pagina/Line", B + "/Operacional/Pagina/Line-Up", "https://www.portodesantos.com.br/"]:
    s, b = get(u)
    t = b.decode("utf-8", "replace")
    print("==", u, s, len(b))
    seen = set()
    for m in re.finditer(r'href="([^"]+)"[^>]*>([^<]{0,80})', t):
        h, x = m.group(1), m.group(2).strip()
        if re.search(r"line|navio|atrac|programa|operac|espera|fundea", h + x, re.I) and h not in seen:
            seen.add(h); print("  ", h[:160], "|", x[:60])
        if len(seen) > 60: break
for u in [B + "/sites/portos/arquivos_restritos/files/documento/2026-08/LINEUP28082026.pdf",
          B + "/sites/portos/arquivos_restritos/files/documento/2026-05/LINE%20UP%20DE%20CARGA%20GERAL%20-%2016.05.2026%2018h00min.pdf"]:
    s, b = get(u)
    print("==", u, s, len(b))
    if b[:4] == b"%PDF":
        from pypdf import PdfReader
        r = PdfReader(io.BytesIO(b))
        print("pages", len(r.pages))
        for i, p in enumerate(r.pages[:3]):
            print("--- page", i)
            print("\n".join(p.extract_text().splitlines()[:140]))
