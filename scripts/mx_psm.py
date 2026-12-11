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
    h, f = hidden(adv, "j_idt9")
    for tipo, d1, d2 in (("30", "01/11/2026", "10/12/2026"), ("2", "01/12/2026", "10/12/2026")):
        q = dict(h, calendar1=d1, calendar2=d2, pClave="", numPub="", tipoPublicacionesGB=tipo, j_idt18="Buscar")
        res, u3 = req(BASE + "busqueda_resultados.jsf", q)
        save("res_tipo" + tipo, res); print("res", tipo, u3, len(res))
        if tipo == "30":
            h2, f2 = hidden(res, "j_idt9")
            for fld in ("j_idt37", "j_idt25"):
                q2 = dict(h2, calendar1=d1, calendar2=d2, pClave="", numPub="", tipoPublicacionesGB=tipo)
                q2[f"tabla:0:{fld}"] = f"tabla:0:{fld}"
                r = urllib.request.Request(BASE + "busqueda_resultados.jsf", data=urllib.parse.urlencode(q2).encode(), headers={"User-Agent": UA})
                with op.open(r, timeout=120) as fh:
                    raw = fh.read(); ct = fh.headers.get("Content-Type", ""); cd = fh.headers.get("Content-Disposition", "")
                pth = pathlib.Path(f"/tmp/mx_psm_{now()[:10]}_row0_{fld}" + (".pdf" if "pdf" in ct else ".html"))
                pth.write_bytes(raw); store_release("mx_psm-debug", "debug", pth); print("row0", fld, ct, cd, len(raw), fh.geturl())
            # page 2 through the PrimeFaces paginator
            q3 = dict(h2, calendar1=d1, calendar2=d2, pClave="", numPub="", tipoPublicacionesGB=tipo)
            q3.update({"jakarta.faces.partial.ajax": "true", "jakarta.faces.source": "tabla", "jakarta.faces.partial.execute": "tabla", "jakarta.faces.partial.render": "tabla",
                       "tabla": "tabla", "tabla_pagination": "true", "tabla_first": "20", "tabla_rows": "20", "tabla_encodeFeature": "true"})
            pg, _ = req(BASE + "busqueda_resultados.jsf", q3)
            save("page2", pg); print("page2", len(pg))


if __name__ == "__main__":
    explore()
