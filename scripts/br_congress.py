"""Brazil: Congress meetings and hearings from the official open-data APIs, from 2023 onwards.

Chamber of Deputies events (dadosabertos.camara.leg.br, JSON) and Senate committee meeting agendas
(legis.senado.leg.br, XML), saved per month in git (compressed). Recent months are re-fetched.
"""
import datetime as dt
import gzip
import json
import urllib.parse

from common import DATA, Stop, get, load, now, save

SID = "br_congress"


def months():
    m, out = dt.date(2023, 1, 1), []
    while m <= dt.date.today():
        out.append(m)
        m = (m.replace(day=28) + dt.timedelta(days=4)).replace(day=1)
    return out


def main():
    man = load(f"{SID}/manifest.json", {"source": "Brazil: Chamber of Deputies events and Senate committee agendas", "months": {}})
    recent = {m.isoformat() for m in months()[-2:]}
    try:
        for m in reversed(months()):
            key = m.isoformat()
            if key in man["months"] and key not in recent:
                continue
            end = (m.replace(day=28) + dt.timedelta(days=4)).replace(day=1) - dt.timedelta(days=1)
            events, page = [], 1
            while True:
                q = {"dataInicio": m.isoformat(), "dataFim": end.isoformat(), "itens": 100, "pagina": page, "ordem": "ASC", "ordenarPor": "dataHoraInicio"}
                j = json.loads(get("https://dadosabertos.camara.leg.br/api/v2/eventos?" + urllib.parse.urlencode(q), headers={"Accept": "application/json"}))
                events.extend(j.get("dados", []))
                if not any(l.get("rel") == "next" for l in j.get("links", [])):
                    break
                page += 1
            senate = get(f"https://legis.senado.leg.br/dadosabertos/comissao/agenda/{m:%Y%m%d}/{end:%Y%m%d}", timeout=300)
            d = DATA / SID / f"{m:%Y}"
            d.mkdir(parents=True, exist_ok=True)
            with gzip.open(d / f"{m:%Y-%m}_camara_eventos.json.gz", "wt", encoding="utf-8") as fh:
                json.dump(events, fh, ensure_ascii=False)
            (d / f"{m:%Y-%m}_senado_agenda.xml.gz").write_bytes(gzip.compress(senate))
            man["months"][key] = {"camara_events": len(events), "senado_bytes": len(senate), "fetched": now()}
    except Stop:
        pass
    man["last_run"] = now()
    save(f"{SID}/manifest.json", man)
    print(SID, len(man["months"]), "months")


if __name__ == "__main__":
    main()
