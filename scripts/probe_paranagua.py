"""Probe 4: Santos port authority vessel pages (expected, berthed, anchored, sailed)."""
import re, html, urllib.request
UA = {"User-Agent": "Mozilla/5.0 (public-records archive; github.com/argtool27/public-records)"}
def get(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=90) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except Exception as e:
        return str(e)[:120], ""
B = "https://www.portodesantos.com.br/informacoes-operacionais/operacoes-portuarias/navegacao-e-movimento-de-navios/"
s, t = get(B); print("==", B, s, len(t))
links = list(dict.fromkeys(re.findall(r'href="(https://www\.portodesantos\.com\.br/informacoes-operacionais/operacoes-portuarias/navegacao-e-movimento-de-navios/[^"#]+)"', t)))
for h in links: print("  ", h)
for u in links[:9]:
    s, t = get(u); print("==", u[len(B):], s, len(t))
    x = re.sub(r"(?is)<script.*?</script>|<style.*?</style>", "", t)
    k = 0
    for r in re.split(r"(?i)</tr>", x):
        c = [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", c))).strip() for c in re.split(r"(?i)</t[dh]>", r)]
        c = [v for v in c if v]
        if len(c) >= 4:
            print("   R", " | ".join(c)[:300]); k += 1
            if k >= 6: break
    print("   rows", len(re.findall(r"(?i)</tr>", x)), "files", list(dict.fromkeys(re.findall(r'href="([^"]+\.(?:csv|xlsx?|pdf|json))"', t)))[:5], "iframes", re.findall(r'<iframe[^>]+src="([^"]+)"', t)[:3])
