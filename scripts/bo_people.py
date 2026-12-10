"""Argentina: people named in company notices of the Boletín Oficial, second section (founding notices of S.A., S.A.S. and
S.R.L., changes of directors and managers, other company notices), from the gazette archive argtool27/boletin-oficial-archive.

For each notice: the company, its CUIT when given, the notice date and link, and every person named as partner or founder
(a name followed by a DNI) or in a role (presidente, director titular/suplente, gerente, síndico, liquidador, apoderado).
ID numbers (DNI) and people's own CUITs are not kept.

Usage: python3 bo_people.py <archive checkout> <out.jsonl.gz>   (the checkout needs data/index and data/text, second section)
"""
import gzip
import json
import pathlib
import re
import sys
import unicodedata

NAME = r"[A-ZÁÉÍÓÚÑÜ][A-Za-zÁÉÍÓÚÑÜáéíóúñü'´`.\-]+(?:\s+(?:de\s+la\s+|del\s+|de\s+|y\s+)?[A-ZÁÉÍÓÚÑÜ][A-Za-zÁÉÍÓÚÑÜáéíóúñü'´`.\-]+){1,5}"
PARTNER = re.compile(r"(" + NAME + r")\s*,\s*(?:(?:argentin|urugua|paragua|chilen|brasile|venezolan|peruan|bolivian|colombian|español|italian)\w*\s*,\s*)?(?:nacid[oa][^,]{0,40},\s*)?(?:[^,]{0,40},\s*)?(?:D\.?\s?N\.?\s?I\.?|DNI|Pasaporte|C\.?I\.?)\b")
ROLE_WORDS = r"(Presidente|Vicepresidente|Director(?:a)?\s+Titular|Director(?:a)?\s+Suplente|Directores?\s+Titulares|Directores?\s+Suplentes|Director(?:a)?|Gerente\s+General|Socio\s+Gerente|Gerentes?|Administrador(?:a)?\s+(?:Titular|Suplente)|Administrador(?:es|a)?|Síndico\s+(?:Titular|Suplente)|Síndico|Liquidador(?:a)?|Apoderado|Representante\s+Legal)"
ROLE = re.compile(ROLE_WORDS + r"(?:\s*\(?s\)?)?\s*:?\s*(?:a\s+|al\s+Sr\.?\s+|a\s+la\s+Sra\.?\s+)?(" + NAME + r"(?:\s*(?:,|y)\s*" + NAME + r"){0,4})")
STOP = {"Sociedad", "Asamblea", "Directorio", "Reunión", "Socios", "Capital", "Objeto", "Sede", "Duración", "Cierre", "Buenos Aires", "Ciudad", "Ciudad Autónoma",
        "República Argentina", "Registro Público", "Inspección General", "Contador Público", "Escribano", "Escribana", "Abogado", "Abogada", "Autorizado", "Autorizada"}
END = re.compile(r"\ne\.\s*\d{2}/\d{2}/\d{4}\s+N°\s*\d+/\d+\s+v\.\s*\d{2}/\d{2}/\d{4}")
CUIT = re.compile(r"C\.?U\.?I\.?T\.?\s*(?:N[°º]\s*)?:?\s*(3[034])-?(\d{8})-?(\d)")


def fold(s):
    return re.sub(r"[^a-z0-9]+", " ", unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()).strip()


ROLE_SPLIT = re.compile(r"\s+(?:Presidente|Vicepresidente|Director(?:a|es)?|Gerente|Síndico|Suplente|Titular|Administrador(?:a)?|Liquidador(?:a)?|ambos|quienes|con|que|el|la|los|las|en|por|para)\b.*$")


BAD = re.compile(r"\b(COMERCI|CIUDAD|AUT[OÓ]NOMA|BUENOS AIRES|PROVINCIA|PCIA|CABA|TITULAR|DIRECTOR|SUPLENTE|REPRESENTACI|EMPLEAD|LICENCIAD|CONTADOR|ABOGAD|INGENIER|"
                 r"ARQUITECT|SERVICIO|TRATAMIENTO|GESTI[OÓ]N|COMBINAD|OFICINA|ACTIVIDAD|PRODUCT|COMPRA|VENTA|TRANSPORT|CONSTRUCCI|EXPLOTACI|M[EÉ]DIC|DOCENTE|JUBILAD|SOLTER|CASAD|DIVORCIAD|VIUD|ARGENTIN|DOMICILI|SOCIEDAD|ASAMBLEA|ESTATUT|CAPITAL|REP[UÚ]BLICA|NACION|S\.A|S\.R\.L|"
                 r"SRL|SAS|EMPRESARI|PRESIDENT|GERENT|S[IÍ]NDIC|ADMINISTRADOR|AUTORIZAD|ESCRIBAN|REGISTRO|BOLET[IÍ]N|PARTIDO|LOCALIDAD|BARRIO|CALLE|AVENIDA)", re.I)


def clean_name(n):
    n = re.sub(r"\s+", " ", n)
    n = re.sub(r"^.*?\b(?:CABA|Ciudad Autónoma de Buenos Aires|Buenos Aires|Provincia de [A-Za-zÁÉÍÓÚÑáéíóúñ ]+?|Pcia\.? de [A-Za-zÁÉÍÓÚÑáéíóúñ. ]+?)\s+y\s+", "", n)
    n = re.sub(r"^(?:(?:Vice)?presidente|Director(?:a)?|Gerente|Síndico|Suplente|Titular|Sr\.?|Sra\.?|Dr\.?|Dra\.?|Lic\.?|Cdor\.?|Ing\.?)\s+", "", n, flags=re.I)
    n = ROLE_SPLIT.sub("", n).strip(" ,.;")
    if BAD.search(n) or re.search(r"\.\s", n) or not re.search(r"[a-záéíóúñ]|[A-ZÁÉÍÓÚÑ]{2,}\s+[A-ZÁÉÍÓÚÑ]{2,}", n):
        return ""
    words = n.split()
    if len(words) < 2 or len(n) > 70 or any(n.startswith(s) for s in STOP) or fold(n) in {fold(s) for s in STOP}:
        return ""
    return n


SECTIONS = re.compile(r"\n(SOCIEDADES ANÓNIMAS|SOCIEDADES POR ACCIÓN SIMPLIFICADA|SOCIEDADES DE RESPONSABILIDAD LIMITADA|OTRAS SOCIEDADES|CONVOCATORIAS|AVISOS COMERCIALES|EDICTOS JUDICIALES|SUCESIONES|REMATES JUDICIALES|PARTIDOS POLÍTICOS|CITACIONES Y NOTIFICACIONES[^\n]*)\n")
KEEP = {"SOCIEDADES ANÓNIMAS", "SOCIEDADES POR ACCIÓN SIMPLIFICADA", "SOCIEDADES DE RESPONSABILIDAD LIMITADA", "OTRAS SOCIEDADES", "CONVOCATORIAS", "AVISOS COMERCIALES"}


def notices(text, index):
    """Cut a day's text into notices: each runs from the end of the previous one (or a section heading) to its
    'e. dd/mm/yyyy N° n/yy v. dd/mm/yyyy' line; its first line is the company's name. The day's index gives the link."""
    text = text.replace("\xa0", " ")
    body = re.sub(r"\n ?BOLETÍN OFICIAL Nº [^\n]*\n", "\n", re.sub(r"\n?=== page \d+ ===\n?", "\n", text))
    body = body[body.find("CONTRATOS SOBRE PERSONAS JURÍDICAS", body.find("SUMARIO") + 10 if "SUMARIO" in body else 0):]
    links = {re.sub(r"\s+", " ", (n.get("title") or "").replace("\xa0", " ")).strip().upper(): n for n in index}
    heads = [(m.start(), m.group(1)) for m in SECTIONS.finditer(body)]
    prev = 0
    for m in END.finditer(body):
        seg = body[prev:m.start()]
        sec = next((h for p, h in reversed(heads) if p <= m.start()), "")
        prev = m.end()
        seg = SECTIONS.sub("\n", "\n" + seg).strip()
        lines = [l.strip() for l in seg.split("\n") if l.strip() and not re.fullmatch(r"#[IF]\d+[IF]#", l.strip())]
        if not lines or sec not in KEEP or "PERSONAS JURÍDICAS" in lines[0]:
            continue
        title = lines[0].upper() if len(lines[0]) < 150 else ""
        if not title:
            continue
        n = links.get(title) or {"title": lines[0], "category": sec, "url": ""}
        yield {**n, "title": lines[0], "category": n.get("category") or sec}, "\n".join(lines[1:])


def people(seg):
    out = {}
    for m in PARTNER.finditer(seg):
        n = clean_name(m.group(1))
        if n:
            out.setdefault(fold(n), [n, set()])[1].add("Partner or founder")
    for m in ROLE.finditer(seg):
        role = re.sub(r"\s+", " ", m.group(1)).strip()
        role = {"Directores Titulares": "Director Titular", "Directores Suplentes": "Director Suplente", "Gerentes": "Gerente",
                "Administradores": "Administrador"}.get(role, role)
        for part in re.split(r"\s*(?:,|\by\b)\s*", m.group(2)):
            n = clean_name(part)
            if n and len(n.split()) <= 6:
                out.setdefault(fold(n), [n, set()])[1].add(role)
    return [[n, sorted(r)] for n, r in out.values()]


def main(root, out):
    root = pathlib.Path(root)
    n_not = n_ppl = 0
    with gzip.open(out, "wt", encoding="utf-8") as fh:
        for ix in sorted(root.glob("data/index/*/*/*_segunda.json")):
            tx = root / "data/text" / ix.parent.parent.name / ix.parent.name / (ix.stem + ".txt.gz")
            if not tx.exists():
                continue
            try:
                index = json.loads(ix.read_text(encoding="utf-8")).get("notices") or []
                text = gzip.open(tx, "rt", encoding="utf-8", errors="replace").read()
            except Exception as e:
                print(ix.name, e); continue
            date = ix.stem[:10]
            for n, seg in notices(text, index):
                c = CUIT.search(seg)
                ppl = people(seg)
                if not ppl:
                    continue
                fh.write(json.dumps({"date": date, "co": n["title"].strip(), "cuit": "".join(c.groups()) if c else "", "cat": n.get("category") or "",
                                     "url": n.get("url") or "", "people": ppl}, ensure_ascii=False) + "\n")
                n_not += 1; n_ppl += len(ppl)
    print(f"bo_people: {n_not} company notices, {n_ppl} people named")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
