"""Look at the Receita Federal CNPJ share (Nextcloud public share, WebDAV)."""
import base64, re, urllib.request
UA = "public-records archive (+https://github.com/argtool27/public-records)"
TOKEN = "YggdBLfdninEJX9"
def dav(path, depth="1"):
    req = urllib.request.Request("https://arquivos.receitafederal.gov.br/public.php/webdav/" + path, method="PROPFIND",
                                 headers={"User-Agent": UA, "Depth": depth, "Authorization": "Basic " + base64.b64encode(f"{TOKEN}:".encode()).decode()})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode("utf-8", "replace")
try:
    t = dav("")
    hrefs = re.findall(r"<d:href>([^<]+)</d:href>", t)
    print("ROOT", len(hrefs), hrefs[-8:])
    last = sorted(h for h in hrefs if re.search(r"\d{4}-\d{2}/?$", h))[-1]
    sub = last.split("/webdav/")[-1]
    t = dav(sub)
    print("SUB", sub, re.findall(r"<d:href>([^<]+)</d:href>", t)[:40])
    print("SIZES", re.findall(r"<d:getcontentlength>(\d+)", t)[:40])
except Exception as e:
    print("ERR", type(e).__name__, str(e)[:300])
