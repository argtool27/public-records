"""Probe 5: Uruguay ANP pages that list berth-assignment sheets (decretos de atraque) and vessel lists."""
import re, html, urllib.request
UA = {"User-Agent": "Mozilla/5.0 (public-records archive; github.com/argtool27/public-records)"}
def get(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=90) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except Exception as e:
        return str(e)[:120], ""
B = "https://www.anp.com.uy"
s, t = get(B + "/"); print("==", B, s, len(t))
links = list(dict.fromkeys(h for h, x in re.findall(r'href="([^"#]+)"[^>]*>([^<]{0,90})', t) if re.search(r"(?i)buque|atraque|decreto|arribo|operaci|palmira|montevideo|estad|puerto", h + x)))
for h in links[:70]: print("  ", h[:150])
for h in [l for l in links if re.search(r"(?i)buque|atraque|decreto|arribo|palmira", l)][:8]:
    u = h if h.startswith("http") else B + h
    s, t = get(u); print("==", u, s, len(t))
    fl = list(dict.fromkeys(re.findall(r'href="([^"]+\.(?:pdf|xlsx?|csv))"', t, re.I)))
    print("   files", len(fl)); [print("    ", f[:170]) for f in fl[:8]]
    x = re.sub(r"(?is)<script.*?</script>|<style.*?</style>", "", t); k = 0
    for r in re.split(r"(?i)</tr>", x):
        c = [v for v in (re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", c))).strip() for c in re.split(r"(?i)</t[dh]>", r)) if v]
        if len(c) >= 4:
            print("   R", " | ".join(c)[:260]); k += 1
            if k >= 4: break
