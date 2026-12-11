"""One-off look at how Paraguay's DNCP supplier service answers."""
import json, re, urllib.request
UA = {"User-Agent": "Mozilla/5.0 (public-records archive; github.com/argtool27/public-records)"}
def get(u):
    try:
        r = urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=90); return r.status, r.read()
    except Exception as e: return getattr(e, "code", 0), str(e).encode()
D = "https://www.contrataciones.gov.py/datos/api/v3/doc"
st, b = get(D + "/search/suppliers?items_per_page=5&name=copetrol"); print(st, b[:1500].decode("utf-8", "replace"))
ids = [x["id"] for x in json.loads(b).get("list", [])][:2] or ["PY-RUC-80003400-7"]
for i in ids:
    for u in (D + "/suppliers/" + i, D + "/suppliers/" + i.replace("PY-RUC-", ""), "https://www.contrataciones.gov.py/proveedor/" + i.replace("PY-RUC-", "") + ".html", "https://www.contrataciones.gov.py/sin-difusion-convocatoria/proveedor/" + i.replace("PY-RUC-", "") + ".html"):
        st, b = get(u); print("==", u, st, len(b)); t = b.decode("utf-8", "replace")
        if t.lstrip().startswith("{"): print(t[:6000])
        else:
            t = re.sub(r"\s+", " ", re.sub(r"<script.*?</script>|<style.*?</style>|<[^>]+>", " ", t, flags=re.S)); print(t[:5000])
            for k in ("epresentante", "ccionista", "eneficiario", "ocio"): print(k, [t[m.start() - 80:m.start() + 300] for m in re.finditer(k, t)][:3])
for u in (D + "/search/suppliers?items_per_page=1&page=5001", D + "/search/suppliers?items_per_page=1000&page=11"):
    st, b = get(u); print("==", u, st, len(b), b[-300:].decode("utf-8", "replace"))
