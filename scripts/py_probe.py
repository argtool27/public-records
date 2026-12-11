"""One-off look at how Paraguay's Gaceta Oficial and DNCP supplier service answer."""
import io, re, sys, urllib.request, urllib.parse
UA = {"User-Agent": "Mozilla/5.0 (public-records archive; github.com/argtool27/public-records)"}
def get(u, data=None):
    try:
        r = urllib.request.urlopen(urllib.request.Request(u, data=urllib.parse.urlencode(data).encode() if data else None, headers=UA), timeout=90)
        return r.status, r.headers.get("content-type", ""), r.read()
    except Exception as e:
        return getattr(e, "code", 0), str(e)[:200], b""
def text(b): return re.sub(r"\s+", " ", re.sub(r"<script.*?</script>|<style.*?</style>|<[^>]+>", " ", b.decode("utf-8", "replace"), flags=re.S))
G = "https://www.gacetaoficial.gov.py"
st, ct, b = get(G + "/index/detalle_publicacion/97968"); print("DETALLE", st, ct, len(b)); print(text(b)[:1500]); print(re.findall(r'(?:href|data)="(/index/[^"]+)"', b.decode("utf-8", "replace"))[:40])
st, ct, b = get(G + "/index/buscarGacetas", {"numero": "", "fecha": "", "anho": "2026"}); print("BUSCAR", st, ct, len(b)); h = b.decode("utf-8", "replace"); print(text(b)[1200:3000]); print(re.findall(r'href="(/index/[^"]+)"', h)[:60]); print("pag", re.findall(r'href="([^"]*(?:pag|page|offset)[^"]*)"', h)[:10])
st, ct, b = get(G + "/index/buscarContenidos", {"tipoPublicacion": "73589", "numero": "", "contenidoPublicacion": "", "fecha": "", "anho": "2026"}); print("CONT", st, ct, len(b)); h = b.decode("utf-8", "replace"); print(text(b)[1200:3500]); print(re.findall(r'href="(/index/[^"]+)"', h)[:60])
st, ct, b = get(G + "/index/getDocumento/97970"); print("DOC", st, ct, len(b))
if b[:4] == b"%PDF":
    import pypdf
    r = pypdf.PdfReader(io.BytesIO(b)); print("pages", len(r.pages))
    for p in r.pages[:3]: print("PAGE", (p.extract_text() or "")[:2500])
D = "https://www.contrataciones.gov.py/datos/api/v3/doc"
for u in (D + "/search/suppliers?items_per_page=2", D + "/suppliers/80016096-7", D + "/suppliers/PY-RUC-80016096-7", "https://www.contrataciones.gov.py/datos/proveedores"):
    st, ct, b = get(u); print("DNCP", u, st, ct, len(b)); print(b[:3000].decode("utf-8", "replace"))
