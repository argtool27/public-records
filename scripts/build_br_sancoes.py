"""Build the Brazil sanctions set from the CGU registers: CEIS (debarred and suspended suppliers), CNEP (companies
punished under the anti-corruption law, with fines), CEPIM (non-profits barred from federal transfers) and leniency
agreements. Every sanction as published: who, document number, category, dates, sanctioning body, legal basis.
Usage: python3 build_br_sancoes.py OUT_DIR FOLDER   (FOLDER holds ceis/ cnep/ cepim/ acordos-leniencia/ with the CSVs)"""
import collections, csv, glob, hashlib, io, json, os, pathlib, re, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import build_companies as bc  # noqa: E402

C = "Brazil"
X = "https://portaldatransparencia.gov.br/sancoes/consulta"


def rows(folder, sub, pat):
    for f in glob.glob(os.path.join(folder, sub, pat)):
        rd = csv.reader(io.open(f, encoding="latin-1"), delimiter=";")
        head = [h.strip() for h in next(rd)]
        for r in rd:
            yield dict(zip(head, (x.strip() for x in r)))


def main():
    out, folder = pathlib.Path(sys.argv[1]), sys.argv[2]
    ents = {}; n = collections.Counter()
    def ent(doc, name, person):
        k = re.sub(r"\D", "", doc) if not person and re.sub(r"\D", "", doc) else (doc + "|" + name.upper())
        return ents.setdefault(k, {"doc": doc, "n": name, "person": person, "ev": [], "aka": set()})
    for reg, label in (("ceis", "CEIS (debarred or suspended supplier)"), ("cnep", "CNEP (punished under the anti-corruption law)"), ("ceaf", "CEAF (expelled from the federal civil service)")):
        for r in rows(folder, reg, "*.csv"):
            name = r.get("NOME DO SANCIONADO") or r.get("RAZÃO SOCIAL - CADASTRO RECEITA") or ""
            if len(name) < 3:
                continue
            e = ent(r.get("CPF OU CNPJ DO SANCIONADO", ""), name, reg == "ceaf" or r.get("TIPO DE PESSOA", "").upper().startswith("F"))
            for a in (r.get("NOME INFORMADO PELO ÓRGÃO SANCIONADOR"), r.get("RAZÃO SOCIAL - CADASTRO RECEITA"), r.get("NOME FANTASIA - CADASTRO RECEITA")):
                if a and a.upper() != name.upper():
                    e["aka"].add(a)
            fine = r.get("VALOR DA MULTA", "")
            e["ev"].append((r.get("DATA INÍCIO SANÇÃO", ""), label, "; ".join(x for x in (r.get("CATEGORIA DA SANÇÃO", ""), ("from " + r["DATA INÍCIO SANÇÃO"]) if r.get("DATA INÍCIO SANÇÃO") else "",
                            ("to " + r["DATA FINAL SANÇÃO"]) if r.get("DATA FINAL SANÇÃO") else "no end date", ("fine R$ " + fine) if fine and fine not in ("0", "0,00") else "", "by " + r.get("ÓRGÃO SANCIONADOR", "") + (" (" + r["UF ÓRGÃO SANCIONADOR"] + ")" if r.get("UF ÓRGÃO SANCIONADOR") else ""),
                            ("scope: " + r["ABRAGÊNCIA DA SANÇÃO"]) if r.get("ABRAGÊNCIA DA SANÇÃO") else "", ("process " + r["NÚMERO DO PROCESSO"]) if r.get("NÚMERO DO PROCESSO") else "", ("legal basis: " + r["FUNDAMENTAÇÃO LEGAL"][:300]) if r.get("FUNDAMENTAÇÃO LEGAL") else "",
                            ("post: " + r["CARGO EFETIVO"]) if r.get("CARGO EFETIVO") else "", ("position of trust: " + r["FUNÇÃO OU CARGO DE CONFIANÇA"]) if r.get("FUNÇÃO OU CARGO DE CONFIANÇA") else "", ("body: " + r["ÓRGÃO DE LOTAÇÃO"]) if r.get("ÓRGÃO DE LOTAÇÃO") else "",
                            r.get("OBSERVAÇÕES", "")[:300]) if x)))
            n[reg] += 1
    for r in rows(folder, "cepim", "*.csv"):
        if len(r.get("NOME ENTIDADE", "")) < 3:
            continue
        ent(r.get("CNPJ ENTIDADE", ""), r["NOME ENTIDADE"], False)["ev"].append(("", "CEPIM (non-profit barred from federal transfers)", "; ".join(x for x in (r.get("MOTIVO DO IMPEDIMENTO", ""), ("agreement " + r["NÚMERO CONVÊNIO"]) if r.get("NÚMERO CONVÊNIO") else "", "by " + r.get("ÓRGÃO CONCEDENTE", "")) if x)))
        n["cepim"] += 1
    eff = collections.defaultdict(list)
    for r in rows(folder, "acordos-leniencia", "*Efeitos.csv"):
        eff[r.get("ID DO ACORDO", "")].append(" ".join(x for x in (r.get("EFEITO DO ACORDO DE LENIENCIA", ""), r.get("COMPLEMENTO", "")) if x)[:300])
    for r in rows(folder, "acordos-leniencia", "*Acordos.csv"):
        name = next((v for k, v in r.items() if k.startswith("RAZ") and v), "") or next((v for k, v in r.items() if k.startswith("NOME FANT") and v), "")
        if len(name) < 3:
            continue
        ent(r.get("CNPJ DO SANCIONADO", ""), name, False)["ev"].append((r.get("DATA DE INÍCIO DO ACORDO", ""), "Leniency agreement", "; ".join(x for x in (next((v for k, v in r.items() if k.startswith("SITUA")), ""), ("from " + r["DATA DE INÍCIO DO ACORDO"]) if r.get("DATA DE INÍCIO DO ACORDO") else "",
                 ("to " + r["DATA DE FIM DO ACORDO"]) if r.get("DATA DE FIM DO ACORDO") else "", "with " + r.get("ÓRGÃO SANCIONADOR", ""), ("process " + r["NÚMERO DO PROCESSO"]) if r.get("NÚMERO DO PROCESSO") else "", r.get("TERMOS DO ACORDO", "")[:400], "Effects: " + " | ".join(eff.get(r.get("ID DO ACORDO", ""), [])) if eff.get(r.get("ID DO ACORDO", "")) else "") if x)))
        n["leniency"] += 1
    iso = lambda d: "-".join(reversed(d.split("/"))) if re.fullmatch(r"\d\d/\d\d/\d{4}", d or "") else (d or "")
    sh = bc.Shards()
    for k, e in ents.items():
        ev = sorted(e["ev"], key=lambda x: iso(x[0]), reverse=True)
        kinds = collections.Counter(x[1].split(" (")[0] for x in ev)
        head = f"{len(ev)} sanction record{'s' if len(ev) != 1 else ''}: " + ", ".join(f"{t} {c}" for t, c in kinds.most_common())
        if e["person"]:
            for x in ev[:30]:
                sh.person(C, {"n": e["n"].title(), "r": f"SANCTIONED, {x[1]}: {x[2]}; CPF {e['doc']}"[:900], "co": "CGU sanctions registers", "x": X})
        else:
            rid = "BRSAN" + hashlib.sha1(k.encode()).hexdigest()[:12]
            sh.company(C, {"id": rid, "n": e["n"], "t": ("CNPJ " + e["doc"]) if e["doc"] else "", "e": "Sanctioned company or organisation", "s": head[:200], "k": (ev[0][1] + ": " + ev[0][2])[:200],
                           "h": ("Also named: " + "; ".join(sorted(e["aka"]))[:300]) if e["aka"] else "", "x": X, "src": "Brazil CGU sanctions registers (CEIS, CNEP, CEPIM, leniency)"})
            sh.detail(C, rid, {"kv": [[f"{x[0] or 'undated'}: {x[1]}", x[2]] for x in ev[:60]]})
    bc.DT_META.clear(); bc.DT_RAW = 20_000_000
    shards = bc.write(sh, out)
    for x in shards:
        (out / "z" / x["zip"]).rename(out / "z" / ("bs_" + x["zip"])); x["zip"], x["set"] = "bs_" + x["zip"], "brsanc"
    (out / "brsanc.json").write_text(json.dumps({"counts": {"Brazil sanctioned companies and people (CGU: CEIS, CNEP, CEPIM, leniency)": len(ents)}, "shards": shards}, ensure_ascii=False))
    print(json.dumps({"entities": len(ents), "people": sum(1 for e in ents.values() if e["person"]), "rows": n, "shards": len(shards), "mb": round(sum(s["bytes"] for s in shards) / 1e6, 1)}))


if __name__ == "__main__":
    main()
