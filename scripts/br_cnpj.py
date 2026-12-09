"""Brazil: national company register (CNPJ open data, Receita Federal), from its public file share.

Each month Receita publishes the full register. We keep the company files (Empresas), partners and
shareholders (Socios), the code tables, and the establishment files (addresses; very large). Files are
stored as release assets and copied to Backblaze; a run stops at its time budget and the next run continues.
"""
import base64
import re
import urllib.request

from common import Stop, UA, download, load, now, save, store_release

SID, TITLE = "br_cnpj", "Brazil: national company register (CNPJ open data, Receita Federal)"
BASE, TOKEN = "https://arquivos.receitafederal.gov.br/public.php/webdav/", "YggdBLfdninEJX9"
AUTH = {"Authorization": "Basic " + base64.b64encode(f"{TOKEN}:".encode()).decode()}
ORDER = ("Naturezas", "Qualificacoes", "Paises", "Municipios", "Motivos", "Cnaes", "Empresas", "Socios", "Simples", "Estabelecimentos")


def listing(path=""):
    req = urllib.request.Request(BASE + path, method="PROPFIND", headers={"User-Agent": UA, "Depth": "1", **AUTH})
    with urllib.request.urlopen(req, timeout=120) as r:
        return re.findall(r"<d:href>([^<]+)</d:href>", r.read().decode("utf-8", "replace"))


def main():
    man = load(f"{SID}/manifest.json", {"source": TITLE, "months": {}})
    months = sorted(h.rstrip("/").rsplit("/", 1)[-1] for h in listing() if re.search(r"/\d{4}-\d{2}/$", h))
    month = months[-1]
    files = [h.rsplit("/", 1)[-1] for h in listing(month + "/") if h.endswith(".zip")]
    files.sort(key=lambda f: (next((i for i, p in enumerate(ORDER) if f.startswith(p)), 99), f))
    got = man["months"].setdefault(month, {"files": {}})
    for f in files:
        if f in got["files"]:
            continue
        out = f"/tmp/{month}_{f}"
        try:
            sha = download(BASE + f"{month}/{f}", out, headers=AUTH, timeout=1800)
        except Stop:
            break
        import pathlib
        p = pathlib.Path(out)
        ok = store_release(f"{SID}-{month}", f"{TITLE}, {month}", p)
        got["files"][f] = {"sha256": sha, "bytes": p.stat().st_size, "fetched": now(), "asset": p.name, "stored": ok}
        p.unlink()
        save(f"{SID}/manifest.json", man)
    got["complete"] = all(f in got["files"] for f in files)
    man["latest"] = month
    if got["complete"]:
        man["latest_complete"] = month
    man["last_run"] = now()
    save(f"{SID}/manifest.json", man)
    print(f"br_cnpj {month}: {len(got['files'])} of {len(files)} files")


if __name__ == "__main__":
    main()
