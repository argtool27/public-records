"""US federal court cases on Latin American companies, states and people, gathered with the CourtListener connector
(its API needs a token from servers, so these are looked up by hand and kept here).

Usage: python3 us_courts_seed.py <seed.jsonl> <out.jsonl.gz>
Each seed line: CourtListener docket fields (caseName, court_id, docketNumber, dateFiled, dateTerminated, docket_id) plus
topic and anything else read from the docket (judge, kind, entries). Writes the courts.py record format.
"""
import gzip
import json
import sys

COURTS = {"nysb": "U.S. Bankruptcy Court, S.D. New York", "nysd": "U.S. District Court, S.D. New York", "nyed": "U.S. District Court, E.D. New York",
          "flsb": "U.S. Bankruptcy Court, S.D. Florida", "flsd": "U.S. District Court, S.D. Florida", "txsb": "U.S. Bankruptcy Court, S.D. Texas",
          "txsd": "U.S. District Court, S.D. Texas", "dcd": "U.S. District Court, District of Columbia", "ded": "U.S. District Court, District of Delaware",
          "ca2": "U.S. Court of Appeals, Second Circuit", "ca3": "U.S. Court of Appeals, Third Circuit", "ca11": "U.S. Court of Appeals, Eleventh Circuit",
          "jpml": "U.S. Judicial Panel on Multidistrict Litigation"}


def main(seed, out):
    recs = {}
    for line in open(seed, encoding="utf-8"):
        if not line.strip():
            continue
        x = json.loads(line)
        did = x["docket_id"]
        court = COURTS.get(x["court_id"], x["court_id"])
        kind = x.get("kind") or ("Bankruptcy case" if x["court_id"].endswith("b") else "Appeal" if x["court_id"].startswith("ca") else "Federal court case")
        entries = x.get("entries") or []
        summary = "; ".join(s for s in [f"Topic: {x['topic']}", f"{court}, case {x['docketNumber']}", f"filed {x.get('dateFiled') or 'date not shown'}",
                                         f"closed {x['dateTerminated']}" if x.get("dateTerminated") else "open", f"judge {x['judge']}" if x.get("judge") else "",
                                         f"last filing {x['last_filing']}" if x.get("last_filing") else ""] if s)
        text = "\n".join([x.get("caseName", ""), summary] + [f"Docket entry {e.get('entry_number', '')} ({e.get('date_filed', '')}): {e.get('description', '')}" for e in entries])
        recs[did] = {"id": f"CL{did}", "country": "United States", "court": court, "kind": kind, "date": x.get("dateFiled") or "", "case": x["docketNumber"],
                     "judge": x.get("judge", ""), "title": f"{x['caseName']} ({court}, {x['docketNumber']})", "summary": summary, "text": text,
                     "url": f"https://www.courtlistener.com/docket/{did}/docket/", "matched_terms": [x["topic"]], "fields": x}
    with gzip.open(out, "wt", encoding="utf-8") as fh:
        for r in sorted(recs.values(), key=lambda r: r["date"], reverse=True):
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(len(recs), "cases")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
