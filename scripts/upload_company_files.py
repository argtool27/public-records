"""Upload the changed company files of a build to the app-data-co releases. GitHub allows 1,000 files per release, so
the files are spread over app-data-co, app-data-co-2 ... app-data-co-6: a file that already exists in one of them is
replaced there; a new file goes to the first release with room. Nothing is deleted.
Usage: python3 upload_company_files.py CO_DIR OLD_MANIFEST_JSON   (needs GH_TOKEN and GITHUB_REPOSITORY)"""
import concurrent.futures, json, os, pathlib, subprocess, sys, time

RELS = ["app-data-co"] + [f"app-data-co-{i}" for i in range(2, 7)]
REPO = os.environ.get("GITHUB_REPOSITORY", "argtool27/public-records")
CAP = 990


def gh(*a):
    return subprocess.run(["gh", *a], capture_output=True, text=True)


def assets(tag):
    r = gh("api", f"repos/{REPO}/releases/tags/{tag}", "--jq", ".id")
    if r.returncode != 0:
        return None
    out = gh("api", "--paginate", f"repos/{REPO}/releases/{r.stdout.strip()}/assets?per_page=100", "--jq", '.[]|.name+"\t"+(.digest // "")')
    return {l.split("\t")[0]: l.split("\t")[1][7:23] if "\t" in l else "" for l in out.stdout.split("\n") if l}   # name -> first 16 hex of its sha256


def main():
    co, oldp = pathlib.Path(sys.argv[1]), sys.argv[2]
    try:
        old = json.load(open(oldp))
    except Exception:
        old = {}
    prev = {s["zip"]: s.get("sha") for s in (old.get("companies") or {}).get("shards", [])}
    comp = json.load(open(co / "companies.json"))
    where, count, digest = {}, {}, {}
    for tag in RELS:
        a = assets(tag)
        if a is None:
            count[tag] = None; continue
        count[tag] = len(a)
        for n, d in a.items():
            if n not in where:
                where[n] = tag; digest[n] = d
    todo = []
    for s in comp["shards"]:
        z = s["zip"]; stored = z.replace(" ", ".")          # GitHub stores spaces in asset names as dots
        p = co / "z" / z
        if not p.exists():
            continue                                          # a kept file of a group that failed: already published
        if stored in where:
            if digest.get(stored) != s["sha"] and (digest.get(stored) or prev.get(z) != s["sha"]):
                todo.append((p, where[stored]))               # content differs from what is stored: replace it where it is
        else:
            tag = next(t for t in RELS if (count[t] or 0) < CAP)
            if count[tag] is None:
                gh("release", "create", tag, "-R", REPO, "--title", "App data: company registers (" + tag + ")", "--notes", "Derived company and people search files for the companies apps, replaced on each build.")
                count[tag] = 0
            count[tag] += 1; todo.append((p, tag))
    print(len(todo), "files to upload;", {t: c for t, c in count.items() if c is not None}, flush=True)

    def up(job):
        p, tag = job
        for i in range(8):                                    # GitHub throttles bursts of uploads: back off up to several minutes
            r = gh("release", "upload", tag, str(p), "--clobber", "-R", REPO)
            if r.returncode == 0:
                time.sleep(0.5)
                return None
            time.sleep(min(30 * (i + 1), 180))
        return f"{p.name} -> {tag}: {r.stderr.strip()[:160]}"
    with concurrent.futures.ThreadPoolExecutor(3) as ex:
        res = list(ex.map(up, todo))
    left = [job for job, b in zip(todo, res) if b]
    for attempt in range(3):                                  # a second and third pass, one at a time, for anything that failed
        if not left:
            break
        time.sleep(120)
        res = [up(job) for job in left]
        left = [job for job, b in zip(left, res) if b]
    bad = [b for b in res if b] if left else []
    print("uploaded", len(todo) - len(bad), "failed", len(bad), bad[:5], flush=True)
    if bad:
        sys.exit(1)


if __name__ == "__main__":
    main()
