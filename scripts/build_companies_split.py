"""Full company build in country groups, one process per group, so memory is released between groups (a single
process for every country was being killed on the runner). Each group is a fast build (ONLY=...); the parts are merged
into OUT/companies.json and OUT/z. If a group fails, that group's files and counts from the last published manifest
are kept, so one broken register does not remove a country from the apps.
Usage: python3 build_companies_split.py OUT_DIR"""
import json, os, pathlib, shutil, subprocess, sys, urllib.request

GROUPS = [["Peru"], ["Argentina"], ["Chile"], ["Brazil"], ["Colombia"], ["Mexico"],
          ["Paraguay", "Uruguay", "Ecuador", "Dominican Republic", "Guatemala", "Honduras", "Panama", "Costa Rica", "Bolivia"]]
OLD = "https://github.com/argtool27/public-records/releases/download/app-data/manifest.json"


def main():
    out = pathlib.Path(sys.argv[1]); (out / "z").mkdir(parents=True, exist_ok=True)
    here = pathlib.Path(__file__).resolve().parent
    counts, errors, shards, failed = {}, [], [], []
    for i, grp in enumerate(GROUPS):
        part = out / f"part{i}"
        r = subprocess.run([sys.executable, str(here / "build_companies.py"), str(part)], env={**os.environ, "ONLY": ",".join(grp)})
        ok = r.returncode == 0 and (part / "companies.json").exists()
        if ok:
            m = json.loads((part / "companies.json").read_text())
            for k, v in (m.get("counts") or {}).items():
                if v or k not in counts:
                    counts[k] = max(v or 0, counts.get(k, 0))
            errors += m.get("errors") or []
            shards += m.get("shards") or []
            for z in ((part / "z").glob("*.zip") if (part / "z").exists() else []):
                shutil.move(str(z), str(out / "z" / z.name))
        else:
            failed.append(grp); errors.append(f"group {'+'.join(grp)} failed to build (exit {r.returncode}); its previous files are kept")
        shutil.rmtree(part, ignore_errors=True); shutil.rmtree("/tmp/cobuild", ignore_errors=True)
        print("group", grp, "ok" if ok else "FAILED", flush=True)
    if failed:
        try:
            old = json.load(urllib.request.urlopen(OLD, timeout=120)).get("companies") or {}
        except Exception as e:
            old = {}; errors.append(f"old manifest not readable: {e!r}"[:200])
        for grp in failed:
            shards += [s for s in old.get("shards") or [] if s.get("country") in grp and not s.get("set")]
            for k, v in (old.get("counts") or {}).items():
                if any(k.startswith(c + " ") for c in grp) and v:
                    counts[k] = v
    (out / "companies.json").write_text(json.dumps({"counts": counts, "errors": errors, "shards": shards}, ensure_ascii=False))
    print(json.dumps({"shards": len(shards), "failed": failed, "errors": errors[:10]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
