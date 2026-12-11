"""Brazil, Paraná ports (Paranaguá and Antonina): public vessel line-up.

Keeps dated copies of (1) the port authority's public line-up page (every vessel berthed, scheduled, waiting, expected
and recently sailed: programme number, DUV, berth, vessel, IMO, direction, shipping agency, port operator, cargo, tonnes,
dates) and (2) the line-up minutes it posts as PDF (grain export corridor with exporter and terminal per vessel, bulk
imports, liquids, general cargo). The site only shows the latest files, so each run stores what is posted that day.
"""
import gzip, json, os, pathlib, re, subprocess, urllib.parse, urllib.request
from common import now, store_release

UA = {"User-Agent": "Mozilla/5.0 (public-records archive; github.com/argtool27/public-records)"}
TAG, TITLE = "br_paranagua-files", "Brazil: Paraná ports (Paranaguá, Antonina) vessel line-up, dated snapshots and minutes (Portos do Paraná)"
B = "https://www.portosdoparana.pr.gov.br"
LINEUP = "http://www.appaweb.appa.pr.gov.br/appaweb/pesquisa.aspx?WCI=relLineUpRetroativo"
PAGES = ["Atas-do-Line", "Graneis-de-Importacao-e-Carga-Geral", "Resumo-da-Programacao", "Ranking-de-Exportadores-Corredor-de-Exportacoes"]


def get(u):
    with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=120) as r:
        return r.read()


def have():
    r = subprocess.run(["gh", "api", "--paginate", f"repos/{os.environ.get('GITHUB_REPOSITORY', 'argtool27/public-records')}/releases/tags/{TAG}", "--jq", ".assets[].name"], capture_output=True, text=True)
    return set(r.stdout.split())


def put(name, data):
    p = pathlib.Path("/tmp") / name
    with gzip.open(p, "wb") as fh:
        fh.write(data)
    print("stored" if store_release(TAG, TITLE, p) else "not stored", name, len(data))


SANTOS = "https://www.portodesantos.com.br/informacoes-operacionais/operacoes-portuarias/navegacao-e-movimento-de-navios/"


def santos():
    """Port of Santos: the port authority's public vessel pages (expected, scheduled berthings, anchored, berthed)."""
    global TAG, TITLE
    keep = TAG, TITLE
    TAG, TITLE = "br_santos-files", "Brazil: Port of Santos vessel pages, dated snapshots (Autoridade Portuária de Santos)"
    for pg in ("navios-esperados-carga", "atracacoes-programadas", "navios-fundeados", "atracados-porto-terminais", "navios-esperados-passageiros"):
        try:
            b = get(SANTOS + pg + "/")
            if b"IMO" in b or b"DUV" in b:
                put(f"br_santos_{pg}_{now()[:13].replace(':', '')}.html.gz", b)
            else:
                print("santos page without table", pg, len(b))
        except Exception as e:
            print("santos failed", pg, repr(e)[:160])
    TAG, TITLE = keep


def main():
    try:
        santos()
    except Exception as e:
        print("santos failed", repr(e)[:160])
    got = have()
    try:
        b = get(LINEUP)
        if b"Embarca" in b:
            put(f"br_paranagua_lineup_{now()[:13].replace(':', '')}.html.gz", b)
        else:
            print("line-up page without table", len(b))
    except Exception as e:
        print("line-up page failed", repr(e)[:160])
    seen = set()
    for pg in PAGES:
        try:
            t = get(f"{B}/Operacional/Pagina/{pg}").decode("utf-8", "replace")
        except Exception as e:
            print(pg, "failed", repr(e)[:120]); continue
        for h in dict.fromkeys(re.findall(r'href="([^"]+\.pdf)"', t, re.I)):
            u = h if h.startswith("http") else B + h
            raw = urllib.parse.unquote(u.rsplit("/", 1)[-1])
            if not re.search(r"(?i)line|atrac|resumo|ata |ranking", raw) or u in seen:
                continue
            seen.add(u)
            month = (re.search(r"/documento/(\d{4}-\d\d)/", u) or [0, ""])[1]
            name = "br_paranagua_" + month + "_" + re.sub(r"[^A-Za-z0-9._-]+", "_", raw.encode("ascii", "ignore").decode()) + ".gz"
            if name in got:
                continue
            try:
                d = get(u.replace(" ", "%20"))
                if d[:4] == b"%PDF":
                    put(name, d)
            except Exception as e:
                print("failed", raw, repr(e)[:120])


if __name__ == "__main__":
    main()
