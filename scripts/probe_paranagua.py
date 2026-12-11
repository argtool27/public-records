"""Probe 6: Valparaíso planning page and other Chilean port schedule pages."""
import re, html, urllib.request
UA = {"User-Agent": "Mozilla/5.0 (public-records archive; github.com/argtool27/public-records)"}
def get(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except Exception as e:
        return str(e)[:120], ""
for u in ["https://pln.puertovalparaiso.cl/pln/", "https://www.puertovalparaiso.cl/planificacion_naviera", "https://www.puertoarica.cl/", "https://www.epi.cl/", "https://www.anfport.cl/", "https://www.puertocoquimbo.cl/",
          "https://www.puertotalcahuano.cl/", "https://www.empormontt.cl/", "https://www.epaustral.cl/", "https://www.puertosanvicente.cl/", "https://www.tps.cl/", "https://www.stiport.com/"]:
    s, t = get(u); print("==", u, s, len(t))
    x = re.sub(r"(?is)<script.*?</script>|<style.*?</style>", "", t)
    seen = []
    for h, a in re.findall(r'href="([^"#]+)"[^>]*>([^<]{0,60})', t):
        if re.search(r"(?i)nave|buque|plani|recalada|program|arribo|sitio|pdf$|xls", h + a) and h not in seen:
            seen.append(h); print("   L", h[:150], "|", a.strip()[:40])
        if len(seen) > 14: break
    for f in re.findall(r'<i?frame[^>]+src="([^"]+)"', t)[:4]: print("   F", f[:160])
    for sc in re.findall(r'<script[^>]+src="([^"]+)"', t)[:0]: print("   S", sc)
    k = 0
    for r in re.split(r"(?i)</tr>", x):
        c = [v for v in (re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", c))).strip() for c in re.split(r"(?i)</t[dh]>", r)) if v]
        if len(c) >= 5:
            print("   R", " | ".join(c)[:260]); k += 1
            if k >= 4: break
    if "pln" in u:
        print("   TEXT", re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", x)))[:500])
        for m in re.findall(r"(?i)(?:url|ajax|fetch|href)\s*[:=(]\s*['\"]([^'\"]{4,120})['\"]", t)[:25]: print("   U", m)
