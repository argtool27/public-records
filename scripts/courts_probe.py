"""Manual probe (round 4): SAIJ facet structure, to page rulings in slices under 1,000 results. Read-only."""
import json
import time
import urllib.parse
import urllib.request

UA = "public-records archive (+https://github.com/argtool27/public-records)"


def q(f, o=0, p=1):
    time.sleep(1.5)
    u = f"https://www.saij.gob.ar/busqueda?o={o}&p={p}&f={urllib.parse.quote(f)}&s=fecha-rango%7CDESC&v=colapsada"
    try:
        j = json.loads(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=60).read())
    except Exception as e:
        print("ERR", f, str(e)[:100]); return None
    return j


def tree(cats, depth=0, out=None):
    out = [] if out is None else out
    for c in cats:
        out.append(("  " * depth) + f"{c.get('facetName')} [{c.get('facetHits')}] more={c.get('hasMoreChildren')}")
        tree(c.get("facetChildren") or [], depth + 1, out)
    return out


base = "Total|Tipo de Documento/Jurisprudencia/Fallo"
j = q(base)
print("\n".join(tree(j["searchResults"]["categoriesResultList"])[:120]))
for f in (base + "|Fecha/2026", base + "|Fecha/2026/12", base + "|Año/2026", base + "|Jurisdicción/Nacional", base + "|Tribunal/CORTE SUPREMA DE JUSTICIA DE LA NACION"):
    j = q(f)
    if j:
        cats = j["searchResults"]["categoriesResultList"]
        tot = next((c["facetChildren"][0]["facetHits"] for c in cats if c.get("facetName") == "Total" and c.get("facetChildren")), None)
        print("==", f, "total", tot)
        print("\n".join(tree(cats)[:40]))
