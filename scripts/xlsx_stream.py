"""Stream the rows of the first sheet of a large .xlsx without loading it into memory (DIAN customs files run to
300 MB). Yields lists of cell strings, in column order."""
import re, zipfile
import xml.etree.ElementTree as ET

NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


def _col(ref):
    n = 0
    for ch in ref:
        if ch.isalpha():
            n = n * 26 + ord(ch.upper()) - 64
        else:
            break
    return n - 1


def rows(path_or_file):
    z = zipfile.ZipFile(path_or_file)
    names = z.namelist()
    ss = []
    if "xl/sharedStrings.xml" in names:
        for ev, el in ET.iterparse(z.open("xl/sharedStrings.xml"), events=("end",)):
            if el.tag == NS + "si":
                ss.append("".join(t.text or "" for t in el.iter(NS + "t")))
                el.clear()
    sheet = sorted(n for n in names if re.match(r"xl/worksheets/sheet\d+\.xml$", n))[0]
    for ev, el in ET.iterparse(z.open(sheet), events=("end",)):
        if el.tag != NS + "row":
            continue
        out = []
        for c in el.iter(NS + "c"):
            i = _col(c.get("r", "")) if c.get("r") else len(out)
            while len(out) < i:
                out.append("")
            t = c.get("t"); v = c.find(NS + "v")
            if t == "s" and v is not None:
                val = ss[int(v.text)]
            elif t == "inlineStr":
                val = "".join(x.text or "" for x in c.iter(NS + "t"))
            else:
                val = v.text if v is not None and v.text is not None else ""
            out.append(val)
        el.clear()
        yield out
