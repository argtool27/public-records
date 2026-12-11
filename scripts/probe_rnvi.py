"""Probe: how SUGEVAL's RNVI web app loads its participant lists (data endpoints)."""
import re
import urllib.request

UA = "Mozilla/5.0 (public-records archive; github.com/argtool27/public-records)"
B = "https://serviciosexternos.sugeval.fi.cr"
for path in ("/RNVIWeb/Participantes/Emisores", "/RNVIWeb/MenuPrincipal/MedidasDisciplinarias"):
    t = urllib.request.urlopen(urllib.request.Request(B + path, headers={"User-Agent": UA}), timeout=60).read().decode("utf-8", "replace")
    print("==", path, len(t))
    for m in re.finditer(r"<script[^>]*src=\"([^\"]+)\"", t):
        print("SRC", m.group(1))
    for sc in re.findall(r"(?s)<script(?![^>]*src)[^>]*>(.*?)</script>", t):
        for line in sc.split("\n"):
            if re.search(r"url|ajax|fetch\(|getJSON|\.post\(|\.get\(|api/", line, re.I):
                print("JS", line.strip()[:220])
    for m in re.finditer(r"(?:data-url|data-source|action)=\"([^\"]+)\"", t):
        print("ATTR", m.group(1))
# the app's own scripts
for src in ("/RNVIWeb/Content/js/Participantes.js", "/RNVIWeb/Content/js/participantes.js", "/RNVIWeb/Content/js/site.js", "/RNVIWeb/Content/js/Site.js"):
    try:
        t = urllib.request.urlopen(urllib.request.Request(B + src, headers={"User-Agent": UA}), timeout=60).read().decode("utf-8", "replace")
        print("==", src, len(t))
        for m in re.finditer(r"url\s*:\s*['\"]([^'\"]+)['\"]", t):
            print("URL", m.group(1))
    except Exception as e:
        print(src, "no:", str(e)[:60])
