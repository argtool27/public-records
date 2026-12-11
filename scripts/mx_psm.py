"""Mexico: PSM (Publicaciones de Sociedades Mercantiles, Secretaría de Economía), the public search of company notices.
Step 1 (explore): save the search pages as files so the collector can be written against the real forms."""
import http.cookiejar, pathlib, re, sys, urllib.parse, urllib.request

from common import now, store_release

BASE = "https://psm.economia.gob.mx/PSM/"
UA = "Mozilla/5.0 (public-records archive; github.com/argtool27/public-records)"
jar = http.cookiejar.CookieJar()
op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))


def req(url, data=None):
    r = urllib.request.Request(url, data=urllib.parse.urlencode(data).encode() if data else None, headers={"User-Agent": UA})
    with op.open(r, timeout=120) as f:
        return f.read().decode("utf-8", "replace"), f.geturl()


def save(name, text):
    p = pathlib.Path(f"/tmp/mx_psm_{now()[:10]}_{name}.html")
    p.write_text(text)
    store_release("mx_psm-debug", "Mexico PSM: pages saved while building the collector", p)


def hidden(html, form_id):
    m = re.search(r'<form id="%s".*?</form>' % re.escape(form_id), html, re.S)
    f = m.group(0) if m else ""
    return dict(re.findall(r'<input[^>]*type="hidden"[^>]*name="([^"]+)"[^>]*value="([^"]*)"', f)), f


def explore():
    html, url = req(BASE + "index2.jsf")
    save("index2", html)
    for form in re.findall(r'<form id="([^"]+)"', html):
        h, f = hidden(html, form)
        print("form", form, h.keys(), re.findall(r'<input[^>]*type="submit"[^>]*name="([^"]+)"', f))
    # advanced search page
    h, f = hidden(html, "j_idt6")
    h["j_idt6:busquedaAvanzada"] = "Búsqueda avanzada"
    act = re.search(r'action="([^"]+)"', f).group(1)
    adv, u2 = req(urllib.parse.urljoin(BASE, act.replace("/PSM/", "")), h)
    save("avanzada", adv); print("avanzada", u2, len(adv))
    # type 30 (shareholder structure notices), last 30 days
    forms = re.findall(r'<form id="([^"]+)"', html)
    for form in forms:
        h, f = hidden(html, form)
        if 'name="consulta"' in f:
            for k in list(h):
                if k not in ("jakarta.faces.ViewState", form):
                    h[k] = "30"
            h["consulta"] = "De acuerdo"
            act = re.search(r'action="([^"]+)"', f).group(1)
            res, u3 = req(urllib.parse.urljoin(BASE, act.replace("/PSM/", "")), h)
            save("tipo30", res); print("tipo30", u3, len(res), h.keys())


if __name__ == "__main__":
    explore()
