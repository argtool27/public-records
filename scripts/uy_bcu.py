"""Uruguay: the registers of the Superintendencia de Servicios Financieros (Banco Central del Uruguay).

One page per supervised institution (banks, insurers, issuers of listed securities, brokers, fund managers, exchange
houses, state-owned companies and others): shareholders with their stake, board, management, statutory auditors,
activities, relevant events (including sanctions) and the list of periodic filings.
"""
import gzip, html, json, pathlib, re, subprocess, time, urllib.request
from common import DEADLINE, load, now, save, store_release
from tls_chain import context

SID, TITLE = "uy_bcu", "Uruguay: financial regulator registers (BCU, Superintendencia de Servicios Financieros)"
B = "https://www.bcu.gub.uy/Servicios-Financieros-SSF/Paginas/"
UA = {"User-Agent": "Mozilla/5.0 (public-records archive; github.com/argtool27/public-records)"}
CTX = context("www.bcu.gub.uy")


def get(u):
    for i in range(3):
        try:
            time.sleep(0.8)
            return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=90, context=CTX).read().decode("utf-8", "replace")
        except Exception as e:
            if getattr(e, "code", 0) in (403, 429):
                raise
            time.sleep(5 * (i + 1))
    return ""


def cell(x):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", x))).strip()


def tables(h):
    """Every table of the page as rows of cells, with the document id of any file link kept in the row."""
    out = []
    for t in re.findall(r"<table.*?</table>", h, re.S | re.I):
        rows = []
        for tr in re.findall(r"<tr.*?</tr>", t, re.S | re.I):
            cs = [cell(c) for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.S | re.I)]
            f = re.search(r"NombreArchivo=([A-Za-z0-9=+/]+)", tr)
            if any(cs):
                rows.append(cs + ([{"file": f.group(1)}] if f else []))
        if rows:
            out.append(rows)
    return out


def institution(n):
    h = get(f"{B}InformacionInstitucion.aspx?nroinst={n}")
    i = h.find('id="DeltaPlaceHolderMain"')
    body = h[i:] if i >= 0 else ""
    txt = cell(re.sub(r"<script.*?</script>|<style.*?</style>", " ", body, flags=re.S))
    m = re.search(r"Razón social:\s*(.*?)\s*Estado:\s*(.*?)\s*Cod\. Inst", txt)
    if not m or not m.group(1).strip():
        return None
    g = lambda a, b: (re.search(re.escape(a) + r"\s*(.*?)\s*" + re.escape(b), txt) or [None, ""])[1].strip()
    return {"id": n, "name": m.group(1).strip(), "status": m.group(2).strip(), "fantasy": g("Nombre Fantasía:", "País:"), "country": g("País:", "Dirección:"), "address": g("Dirección:", "Teléfono:"),
            "web": g("Página Web:", "Correo Electrónico:"), "auditor": g("Auditor externo:", "Auditor LAFT:"), "tables": tables(body), "url": f"{B}InformacionInstitucion.aspx?nroinst={n}"}


def main():
    man = load(f"{SID}/manifest.json", {"source": TITLE})
    ids = set()
    h = get(B + "buscador_Registros.aspx")
    for p in ("Emisores_Lst.aspx", "bolsa_Valores_Lst.aspx"):
        ids |= {int(x) for x in re.findall(r"nroinst=(\d+)", get(B + p))}
    todo = sorted(ids) + [n for n in range(1, 10000) if n not in ids]
    p = pathlib.Path(f"/tmp/{SID}_institutions.jsonl.gz")
    done = set(man.get("checked") or [])
    rows = []
    if done:
        subprocess.run(["gh", "release", "download", f"{SID}-files", "-p", p.name, "-D", "/tmp", "--clobber"], capture_output=True)
        if p.exists():
            rows = [json.loads(l) for l in gzip.open(p, "rt", encoding="utf-8")]
        else:
            done = set()
    miss = 0
    for n in todo:
        if n in done:
            continue
        if time.time() > DEADLINE:
            break
        try:
            r = institution(n)
        except Exception as e:
            print("stopped", n, repr(e)[:200]); break
        done.add(n)
        if r:
            rows.append(r)
    with gzip.open(p, "wt", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    store_release(f"{SID}-files", TITLE, p)
    subprocess.run(["gh", "release", "upload", f"{SID}-files", str(p), "--clobber"], capture_output=True)
    full = len(done) >= len(todo)
    man.update({"institutions": len(rows), "checked": [] if full else sorted(done), "complete": full, "asset": p.name, "last_run": now()})
    save(f"{SID}/manifest.json", man)
    print(len(rows), "institutions;", len(done), "numbers checked")


if __name__ == "__main__":
    main()
