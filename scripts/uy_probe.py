import re, urllib.request, html
from tls_chain import context
H = "www.bcu.gub.uy"; ctx = context(H)
UA = {"User-Agent": "Mozilla/5.0 (public-records archive; github.com/argtool27/public-records)"}
def get(u):
    try:
        r = urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=90, context=ctx); return r.status, r.read().decode("utf-8", "replace")
    except Exception as e: return getattr(e, "code", 0), repr(e)[:300]
B = "https://www.bcu.gub.uy/Servicios-Financieros-SSF/Paginas/"
for p in ("InformacionInstitucion.aspx?nroinst=7202", "bolsa_Valores_Lst.aspx", "buscador_Registros.aspx", "Emisores_Lst.aspx", "impresion_Registros.aspx"):
    st, t = get(B + p); print("=====", p, st, len(t))
    body = t[t.find('id="DeltaPlaceHolderMain"'):] if 'DeltaPlaceHolderMain' in t else t
    print("LINKS", sorted(set(re.findall(r'href="([^"]*(?:nroinst|\.pdf|\.xls|\.csv|\.zip|Lst\.aspx|_Lst|Registro)[^"]*)"', body)))[:80])
    print("SCRIPTS", [x[:200] for x in re.findall(r'(?:url|ajax|fetch|\.asmx|\.ashx|/_api/|_vti_bin)[^"\'\s]{0,150}', body)][:25])
    txt = re.sub(r"\s+", " ", html.unescape(re.sub(r"<script.*?</script>|<style.*?</style>|<[^>]+>", " ", body, flags=re.S))); print(txt[:3500])
