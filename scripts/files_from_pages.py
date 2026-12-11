"""Keep every version of the open-data files a government publishes on a download page.

For each configured page, all links to data files (csv, zip, json, xlsx, xml, rdf, ttl) are followed. A file
is stored again only when its content changes (by checksum); originals go to a release per source, and a
manifest with checksums, sizes and dates is kept in git. Nothing is ever deleted.
Usage: python3 scripts/files_from_pages.py <source_id>
"""
import html
import json
import pathlib
import re
import sys
import urllib.parse

from common import DATA, Stop, download, get, load, now, save, store_release

SOURCES = {
    "cl_infolobby": {"title": "Chile: InfoLobby (lobbying meetings, travel and gifts of officials)",
                     "pages": ["https://www.infolobby.cl/DatosAbiertos/Catalogos", "https://www.infolobby.cl/DatosAbiertos"]},
    "cl_infoprobidad": {"title": "Chile: InfoProbidad (declarations of interests and assets)",
                        "pages": ["https://www.infoprobidad.cl/DatosAbiertos/DatosAbiertos"]},
    "ar_igj": {"title": "Argentina: IGJ and National Companies Register (entities, directors and officers)",
               "ckan": ("https://datos.jus.gob.ar", ["igj", "registro nacional de sociedades"]), "pages": []},
    "pe_sunat_ruc": {"title": "Peru: SUNAT taxpayer register (padrón reducido del RUC)",
                     "direct": ["http://www2.sunat.gob.pe/padron_reducido_ruc.zip", "http://www2.sunat.gob.pe/padron_reducido_local_anexo.zip", "https://www.sunat.gob.pe/descarga/BueCont/BueCont_TXT.zip"], "pages": []},
    "ec_supercias": {"title": "Ecuador: Superintendencia de Compañías company directory and rankings",
                     "direct": [f"https://appscvsmovil.supercias.gob.ec/ranking/recursos/{n}" for n in ("bi_compania.csv", "bi_ranking.csv", "bi_ciiu.csv", "bi_segmento.csv", "indicadores_sector.csv")],
                     "pages": ["https://appscvsmovil.supercias.gob.ec/ranking/reporte.html"]},
    "icij_offshore": {"title": "ICIJ Offshore Leaks database (Panama, Pandora, Paradise Papers and others; published by ICIJ under ODbL)",
                      "direct": ["https://offshoreleaks-data.icij.org/offshoreleaks/csv/full-oldb.LATEST.zip"], "pages": []},
    "uy_rupe": {"title": "Uruguay: RUPE register of state suppliers (monthly extracts)",
                "pages": ["https://catalogodatos.gub.uy/dataset/26f9e1b9-1bef-4900-8815-3003c7d62367"], "ext": r"rupe-[a-z]+-\d{4}\.csv$"},
    "cl_res": {"title": "Chile: Register of Companies and Partnerships (constitutions under Law 20.659)",
               "ckan": ("https://datos.gob.cl", ["registro de empresas y sociedades"], "registro-de-empresas-y-sociedades"), "pages": []},
    "cl_sii": {"title": "Chile: SII lists of companies (legal entities: names, activities, addresses, size band, start dates)",
               "pages": ["https://www.sii.cl/sobre_el_sii/nominapersonasjuridicas.html", "https://www.sii.cl/sobre_el_sii/estadisticas_de_empresas.html"]},
    "ar_afip": {"title": "Argentina: AFIP register of tax IDs (CUIT) with names",
                "direct": ["https://www.afip.gob.ar/genericos/cInscripcion/archivos/apellidoNombreDenominacion.zip"], "pages": []},
    "br_cvm": {"title": "Brazil: CVM open data on listed companies (register, reference forms with directors, board members and shareholders)",
               "direct": ["https://dados.cvm.gov.br/dados/CIA_ABERTA/CAD/DADOS/cad_cia_aberta.csv"]
                         + [f"https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/FRE/DADOS/fre_cia_aberta_{y}.zip" for y in (2025, 2026)]
                         + [f"https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/FCA/DADOS/fca_cia_aberta_{y}.zip" for y in (2025, 2026)], "pages": []},
    "br_tse": {"title": "Brazil: TSE candidates and their declared assets (2022 and 2024 elections)",
               "direct": [f"https://cdn.tse.jus.br/estatistica/sead/odsele/{k}/{k}_{y}.zip" for k in ("bem_candidato", "consulta_cand") for y in (2022, 2024)], "pages": []},
    "do_rnc": {"title": "Dominican Republic: DGII list of all taxpayer numbers (RNC) with names, activity and status",
               "direct": ["https://dgii.gov.do/app/WebApps/Consultas/RNC/DGII_RNC.zip"],
               "pages": ["https://dgii.gov.do/herramientas/consultas/Paginas/RNC.aspx"], "ext": r"[^\s\"']*RNC[^\s\"']*\.(?:zip|txt)"},
    "do_dgcp": {"title": "Dominican Republic: DGCP register of state suppliers (RPE) and debarred suppliers",
                "direct": ["https://www.dgcp.gob.do/new_dgcp/documentos/da/Lista%20de%20Proveedores%20del%20Estado,%20DGCP,%202005%20-%202026.csv",
                           "https://www.dgcp.gob.do/new_dgcp/documentos/da/Lista%20de%20Proveedores%20del%20Estado%20Inhabilitados,%20DGCP,%202010%20-%202026.csv"], "pages": []},
    "bs_judgments": {"title": "Bahamas: Supreme Court and Court of Appeal judgments and rulings (courts.bs)",
                     "pages": ["https://courts.bs/judgments/"], "ext": r"https?://courts\.bs/wp-content/uploads/20(?:2[3-9])/\d\d/[^\s\"'<>]+\.pdf"},
    "pe_osce": {"title": "Peru: OECE/OSCE Registro Nacional de Proveedores - partners/shareholders, legal representatives and boards of state suppliers; sanctions and penalties",
                "direct": ["https://osce-gob-pe.atlassian.net/wiki/rest/api/content/106889267/child/attachment/att106892503/download#conformacion_juridica.csv", "https://osce-gob-pe.atlassian.net/wiki/rest/api/content/106889267/child/attachment/att106893225/download#representantes.csv", "https://osce-gob-pe.atlassian.net/wiki/rest/api/content/106889267/child/attachment/att106893226/download#organos.csv", "https://osce-gob-pe.atlassian.net/wiki/rest/api/content/106889267/child/attachment/att106893229/download#sancionadas.csv", "https://osce-gob-pe.atlassian.net/wiki/rest/api/content/106889267/child/attachment/att106893230/download#penalidades.csv", "https://osce-gob-pe.atlassian.net/wiki/rest/api/content/106889267/child/attachment/att106893224/download#sancionados_multa.csv", "https://osce-gob-pe.atlassian.net/wiki/rest/api/content/106889267/child/attachment/att106893227/download#inhabilitaciones_judiciales.csv"], "pages": []},
    "ar_energia": {"title": "Argentina: Energy Secretariat oil and gas production by well and company (Chapter IV sworn returns)",
                   "pages": ["https://datos.energia.gob.ar/dataset/produccion-de-petroleo-y-gas-por-pozo"],
                   "ext": r"produccion_de_pozos_de_gas_y_petroleo_20(?:25|26)_\d+\.csv$"},
    "py_ocds": {"title": "Paraguay: DNCP procurement data (OCDS), via the Open Contracting Partnership data registry (parties with contact persons, tenders, awards, contracts)",
                "direct": ["https://data.open-contracting.org/en/publication/63/download?name=2026.jsonl.gz#py_dncp_2026.jsonl.gz",
                           "https://data.open-contracting.org/en/publication/63/download?name=2025.jsonl.gz#py_dncp_2025.jsonl.gz"], "pages": []},
    "ec_ocds": {"title": "Ecuador: SERCOP procurement data (OCDS), via the Open Contracting Partnership data registry (suppliers, their contact persons and representatives, awards)",
                "direct": [f"https://data.open-contracting.org/en/publication/110/download?name={y}.jsonl.gz#ec_sercop_{y}.jsonl.gz" for y in (2026, 2025, 2024, 2023)], "pages": []},
    "cl_ocds": {"title": "Chile: ChileCompra / Mercado Público procurement data (OCDS), via the Open Contracting Partnership data registry (suppliers and awards)",
                "direct": [f"https://data.open-contracting.org/en/publication/144/download?name={y}.jsonl.gz#cl_chilecompra_{y}.jsonl.gz" for y in (2026, 2025)], "pages": []},
    "uy_ocds": {"title": "Uruguay: ARCE state purchases (OCDS), via the Open Contracting Partnership data registry (suppliers and awards)",
                "direct": [f"https://data.open-contracting.org/en/publication/43/download?name={y}.jsonl.gz#uy_arce_{y}.jsonl.gz" for y in (2026, 2025, 2024, 2023)], "pages": []},
    "do_ocds": {"title": "Dominican Republic: DGCP procurement data (OCDS), via the Open Contracting Partnership data registry (suppliers and awards)",
                "direct": [f"https://data.open-contracting.org/en/publication/22/download?name={y}.jsonl.gz#do_dgcp_{y}.jsonl.gz" for y in (2026, 2025, 2024, 2023)], "pages": []},
    "br_ocds": {"title": "Brazil: federal government purchases (SEGES Compras.gov.br, OCDS), via the Open Contracting Partnership data registry (suppliers and awards)",
                "direct": [f"https://data.open-contracting.org/en/publication/157/download?name={y}.jsonl.gz#br_compras_{y}.jsonl.gz" for y in (2026, 2025, 2024)], "pages": []},
    "mx_denue": {"title": "Mexico: INEGI DENUE national directory of economic units (all establishments, with legal name, activity, size and address)",
                 "direct": [f"https://www.inegi.org.mx/contenidos/masiva/denue/denue_{i:02d}_csv.zip#mx_denue_{i:02d}_csv.zip" for i in range(1, 33)], "pages": []},
    "br_leniencia": {"title": "Brazil: CGU leniency agreements with companies under the Anti-Corruption Law (Lava Jato and others), full signed texts",
                     "pages": ["https://www.gov.br/cgu/pt-br/assuntos/integridade-privada/acordo-leniencia/acordos-celebrados",
                               "https://www.gov.br/cgu/pt-br/assuntos/integridade-privada/acordo-leniencia/acordos-firmados",
                               "https://www.gov.br/cgu/pt-br/assuntos/integridade-privada/acordo-leniencia"],
                     "ext": r"acordos-firmados/[^?#]+\.pdf$"},
    "br_cgu_pj": {"title": "Brazil: CGU administrative liability proceedings (PAR) against companies, with sanctions and fines",
                  "pages": ["https://www.gov.br/cgu/pt-br/acesso-a-informacao/dados-abertos/arquivos/cgu-pj"]},
    "br_rab": {"title": "Brazil: ANAC Brazilian Aeronautical Register (RAB), every registered aircraft with owner and operator",
               "direct": ["https://sistemas.anac.gov.br/dadosabertos/Aeronaves/RAB/dados_aeronaves.csv#br_rab_dados_aeronaves.csv"], "pages": []},
    "mx_padron": {"title": "Mexico: SAT import and export registers (Padrón de Importadores, Padrón de Importadores de Sectores Específicos, Padrón de Exportadores Sectorial): taxpayers active at the cut-off date, suspended taxpayers, basic-basket importers",
                  "direct": [f"https://www.sat.gob.mx/minisitio/PadronImportadoresExportadores/documentos/{n}.pdf#mx_padron_{n}.pdf" for n in ("Pad_Imp", "Pad_Imp_Sec", "Pad_Exp_Sec", "ContribuyentesSuspendidos", "ImportadoresActivos_CanastaBasica", "Cifras")], "pages": []},
    "do_dga": {"title": "Dominican Republic: DGA customs statistics by chapter, regime and trade agreement 2017 on (no trader names)",
               "direct": ["https://www.aduanas.gob.do/media/gchdob4h/importaciones_por-capitulo_2017_2026.csv#do_dga_importaciones_por_capitulo.csv", "https://www.aduanas.gob.do/media/w1bhaplh/exportaciones_por-capítulo_2017_2026.csv#do_dga_exportaciones_por_capitulo.csv",
                          "https://www.aduanas.gob.do/media/b3tphkw4/exportaciones_por-regimen_2017_2026.csv#do_dga_exportaciones_por_regimen.csv"], "pages": []},
    "mx_sat": {"title": "Mexico: SAT published taxpayer lists (Art. 69 CFF: unpaid, cancelled, not located, convicted, digital seals revoked; Art. 69-B and 69-B Bis: invoice mills and simulated operations)",
               "direct": ['https://wu1agsprosta001.blob.core.windows.net/agsc-publicaciones/Datos_abiertos/Documents_AGR/Cancelados.csv#mx_sat_Cancelados.csv', 'https://wu1agsprosta001.blob.core.windows.net/agsc-publicaciones/Datos_abiertos/Documents_AGR/Exigibles.csv#mx_sat_Exigibles.csv', 'https://wu1agsprosta001.blob.core.windows.net/agsc-publicaciones/Datos_abiertos/Documents_AGR/Firmes.csv#mx_sat_Firmes.csv', 'https://wu1agsprosta001.blob.core.windows.net/agsc-publicaciones/Datos_abiertos/Documents_AGR/No_localizados.csv#mx_sat_No_localizados.csv', 'https://wu1agsprosta001.blob.core.windows.net/agsc-publicaciones/Datos_abiertos/Documents_AGR/Sentencias.csv#mx_sat_Sentencias.csv', 'https://wu1agsprosta001.blob.core.windows.net/agsc-publicaciones/Datos_abiertos/Documents_AGR/CSDsinefectos.csv#mx_sat_CSDsinefectos.csv', 'https://wu1agsprosta001.blob.core.windows.net/agsc-publicaciones/Datos_abiertos/Documents_AGAFF/Listado_completo_69-B.csv#mx_sat_Listado_completo_69-B.csv', 'https://wu1agsprosta001.blob.core.windows.net/agsc-publicaciones/Datos_abiertos/Documents_AGGC/Listado_69_B_Bis_Completo.csv#mx_sat_Listado_69_B_Bis_Completo.csv'], "pages": []},
    "gt_ocds": {"title": "Guatemala: Guatecompras procurement data (Ministerio de Finanzas Públicas, OCDS), via the Open Contracting Partnership data registry",
                "direct": [f"https://data.open-contracting.org/en/publication/142/download?name={y}.jsonl.gz#gt_guatecompras_{y}.jsonl.gz" for y in (2026, 2025)], "pages": []},
    "pa_ocds": {"title": "Panama: PanamaCompra procurement data (DGCP, OCDS), via the Open Contracting Partnership data registry",
                "direct": [f"https://data.open-contracting.org/en/publication/120/download?name={y}.jsonl.gz#pa_dgcp_{y}.jsonl.gz" for y in (2026, 2025, 2024, 2023)], "pages": []},
    "bo_ocds": {"title": "Bolivia: SICOES procurement data (AGETIC, OCDS), via the Open Contracting Partnership data registry",
                "direct": ["https://data.open-contracting.org/en/publication/20/download?name=full.jsonl.gz#bo_agetic_full.jsonl.gz"], "pages": []},
    "mx_ocds": {"title": "Mexico: CompraNet federal procurement (OCDS, QuiénEsQuién.Wiki), via the Open Contracting Partnership data registry",
                "direct": ["https://data.open-contracting.org/en/publication/33/download?name=full.jsonl.gz#mx_qqw_full.jsonl.gz"], "pages": []},
    "cr_ocds": {"title": "Costa Rica: Poder Judicial procurement (OCDS), via the Open Contracting Partnership data registry",
                "direct": [f"https://data.open-contracting.org/en/publication/16/download?name={y}.jsonl.gz#cr_pj_{y}.jsonl.gz" for y in (2026, 2025, 2024, 2023, 2022, 2021, 2020, 2019, 2018)], "pages": []},
    "hn_ocds": {"title": "Honduras: ONCAE HonduCompras procurement data (OCDS), via the Open Contracting Partnership data registry",
                "direct": [f"https://data.open-contracting.org/en/publication/122/download?name={y}.jsonl.gz#hn_oncae_{y}.jsonl.gz" for y in (2026, 2025, 2024, 2023)], "pages": []},
    "py_ruc": {"title": "Paraguay: DNIT taxpayer register (RUC, with equivalences)",
               "pages": ["https://www.dnit.gov.py/web/portal-institucional/listado-de-ruc-con-sus-equivalencias"],
               "ext": r"/documents/[^\s\"']*ruc\d\.zip"},
    "br_eagendas": {"title": "Brazil: e-Agendas (diaries of federal executive officials)",
                    "pages": ["https://www.gov.br/cgu/pt-br/acesso-a-informacao/dados-abertos/arquivos/agenda-de-autoridades"]},
}
EXT = re.compile(r"\.(csv|zip|json|xlsx?|xml|rdf|ttl|nt|gz)(\?|$)", re.I)


def main(sid):
    cfg = SOURCES[sid]
    man = load(f"{sid}/manifest.json", {"source": cfg["title"], "files": {}})
    tmp = pathlib.Path("/tmp") / sid
    tmp.mkdir(parents=True, exist_ok=True)
    links = []
    for page in cfg["pages"]:
        try:
            t = get(page).decode("utf-8", "replace")
        except Exception as e:
            man.setdefault("errors", []).append(f"{now()} {page}: {str(e)[:160]}")
            continue
        for href in re.findall(r'href="([^"]+)"', t):
            u = urllib.parse.urljoin(page, html.unescape(href))
            if (re.search(cfg["ext"], u) if cfg.get("ext") else EXT.search(u)) and u not in links:
                links.append(u)
    for u in cfg.get("direct", []):
        if u not in links:
            links.append(u)
    if cfg.get("ckan"):
        base, queries = cfg["ckan"][:2]
        only = cfg["ckan"][2] if len(cfg["ckan"]) > 2 else None
        for q in queries:
            try:
                j = json.loads(get(f"{base}/api/3/action/package_search?" + urllib.parse.urlencode({"q": q, "rows": 50})))
                for pkg in j["result"]["results"]:
                    if only and pkg.get("name") != only:
                        continue
                    for res in pkg.get("resources", []):
                        u = res.get("url", "")
                        if u and EXT.search(u) and u not in links:
                            links.append(u)
            except Exception as e:
                man.setdefault("errors", []).append(f"{now()} ckan {q}: {str(e)[:160]}")
    man["links_seen"] = links
    added = 0
    import datetime as _dt
    for u in links:
        prev = man["files"].get(u, {})
        lc = prev.get("last_checked")
        if lc and (_dt.datetime.now(_dt.timezone.utc) - _dt.datetime.fromisoformat(lc)).total_seconds() < 20 * 3600:
            continue  # bulk files are re-checked once a day
        path = urllib.parse.urlparse(u).path
        if cfg.get("ext"):  # links like /documents/…/ruc0.zip/<uuid>: name the file after its .zip part
            path = re.sub(r"(\.zip)/[^/]*$", r"\1", path)
        name = re.sub(r"[^A-Za-z0-9._-]+", "_", path.rsplit("/", 1)[-1] or "file")[:120]
        if "#" in u:  # direct links whose path has no useful name carry it after '#'
            name = re.sub(r"[^A-Za-z0-9._-]+", "_", u.rsplit("#", 1)[1])[:120]
        f = tmp / name
        try:
            sha = download(u, f)
        except Stop:
            break
        except Exception as e:
            man.setdefault("errors", []).append(f"{now()} {u}: {str(e)[:160]}")
            continue
        with open(f, "rb") as fh:
            first = fh.read(512)
        if name.lower().endswith(".zip") and not first.startswith(b"PK") or (name.lower().endswith((".zip", ".csv")) and b"<html" in first.lower()):
            man.setdefault("errors", []).append(f"{now()} {u}: the site answered with a web page, not the file (moved?)")
            f.unlink()
            continue
        entry = man["files"].setdefault(u, {"versions": []})
        if entry["versions"] and entry["versions"][-1]["sha256"] == sha:
            last = entry["versions"][-1]
            if not last.get("stored"):  # an earlier upload failed: try again with the same name
                stamped = tmp / last["asset"]
                f.rename(stamped)
                last["stored"] = store_release(f"{sid}-files", cfg["title"], stamped)
                stamped.unlink()
            else:
                f.unlink()
            entry["last_checked"] = now()
            continue
        stamped = tmp / f"{now()[:10]}_{sha[:10]}_{name}"
        f.rename(stamped)
        ok = store_release(f"{sid}-files", cfg["title"], stamped)
        entry["versions"].append({"sha256": sha, "bytes": stamped.stat().st_size, "fetched": now(), "asset": stamped.name, "stored": ok})
        entry["last_checked"] = now()
        stamped.unlink()
        added += 1
    man["last_run"] = now()
    man["errors"] = man.get("errors", [])[-30:]
    save(f"{sid}/manifest.json", man)
    print(f"{sid}: {len(links)} files linked, {added} new versions stored")


if __name__ == "__main__":
    main(sys.argv[1])
