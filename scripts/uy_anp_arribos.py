"""Uruguay: vessel arrivals at the ports run by the port authority (ANP: Montevideo, Nueva Palmira, Fray Bentos,
Paysandú, Juan Lacaze, Salto, La Paloma), from ANP's public "Consulta de arribos" page.

The page is a form (dates up to 90 days apart) that produces a PDF listing. This script opens it in a headless browser
the way a visitor would, one period at a time with pauses, saves each PDF's text (gzip) to the release
uy_anp_arribos-files. Periods already stored are skipped unless they include today.
Env: UY_FROM (YYYY-MM, default 24 months back), UY_DETAIL=1 for the detailed listing of the last 14 days only.
"""
import datetime, gzip, io, os, pathlib, re, subprocess, sys, time
from common import store_release

URL = "https://aplicaciones.anp.com.uy/SGPMP_Consultas/servlet/com.anp.sgp.consultas.narribosprevistos"
TAG, TITLE = "uy_anp_arribos-files", "Uruguay: vessel arrivals at ANP ports (Consulta de arribos), text of the public listings by period"
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130 Safari/537.36 (public-records archive; github.com/argtool27/public-records)"


def have():
    r = subprocess.run(["gh", "api", "--paginate", f"repos/{os.environ.get('GITHUB_REPOSITORY', 'argtool27/public-records')}/releases/tags/{TAG}", "--jq", ".assets[].name"], capture_output=True, text=True)
    return set(r.stdout.split())


def pdf_text(b):
    from pypdf import PdfReader
    r = PdfReader(io.BytesIO(b))
    return len(r.pages), "\n\f".join(p.extract_text() or "" for p in r.pages)


def run(page, d0, d1, detail):
    page.goto(URL, wait_until="networkidle", timeout=120000)
    time.sleep(3)
    for name, d, hm in (("vVIAETA", d0, "0000"), ("vVIAETAFIN", d1, "2359")):
        el = page.locator(f"[name={name}]")
        el.click()
        time.sleep(0.5)
        el.press_sequentially(d.strftime("%d%m%Y") + hm, delay=80)
        if d.strftime("%d/%m/%Y") not in el.input_value():  # the date mask did not take the keys: set the value directly
            el.fill(d.strftime("%d/%m/%Y") + " " + hm[:2] + ":" + hm[2:])
        el.press("Tab")
    box = page.locator("[name=vDETALLEDEARRIBOS]")
    if box.is_checked() != detail:
        box.click()
    time.sleep(1)
    page.evaluate("window.open = function () { return null }")  # the listing is fetched below instead of in a pop-up
    page.locator("[name=BTNCONFIRMAR]").click()
    time.sleep(6)
    msg = re.sub(r"\s+", " ", page.inner_text("body"))[:90]
    vals = [page.locator(f"[name={n}]").input_value() for n in ("vVIAETA", "vVIAETAFIN")]
    print("uy_anp form", vals, "|", msg)
    if "exito" not in msg.lower():
        return b""
    rep = URL.rsplit("/", 1)[0] + "/com.anp.sgp.consultas.ararribosprevistos"
    r = page.context.request.get(rep, timeout=600000)
    return r.body() if r.ok else b""


def main():
    from playwright.sync_api import sync_playwright
    today = datetime.date.today()
    frm = os.environ.get("UY_FROM") or (today - datetime.timedelta(days=730)).strftime("%Y-%m")
    y, m = map(int, frm.split("-"))
    wins, d = [], datetime.date(y, m, 1)
    while d <= today + datetime.timedelta(days=30):
        e = min(d + datetime.timedelta(days=59), today + datetime.timedelta(days=30))
        wins.append((d, e, False)); d = e + datetime.timedelta(days=1)
    if os.environ.get("UY_DETAIL") == "1":
        wins = [(today - datetime.timedelta(days=7), today + datetime.timedelta(days=7), True)]
    got = have()
    with sync_playwright() as pw:
        br = pw.chromium.launch()
        page = br.new_context(user_agent=UA, locale="es-UY").new_page()
        done = 0
        for d0, d1, detail in wins:
            name = f"uy_anp_arribos_{'detalle_' if detail else ''}{d0}_{d1}.txt.gz"
            if name in got and d1 < today - datetime.timedelta(days=3):
                continue
            try:
                b = run(page, d0, d1, detail)
            except Exception as e:
                print("uy_anp failed", d0, d1, repr(e)[:200]); time.sleep(20); continue
            if b[:4] != b"%PDF":
                print("uy_anp no pdf", d0, d1, len(b), b[:80]); continue
            n, txt = pdf_text(b)
            p = pathlib.Path("/tmp") / name
            with gzip.open(p, "wt", encoding="utf-8") as fh:
                fh.write(txt)
            print("uy_anp", d0, d1, "pages", n, "chars", len(txt), "stored" if store_release(TAG, TITLE, p) else "not stored")
            if not done:
                print("\n".join(txt.splitlines()[:45]))
            done += 1
            time.sleep(8)
        br.close()


if __name__ == "__main__":
    main()
