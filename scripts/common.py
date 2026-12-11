"""Shared helpers: polite HTTP, time budget, release storage for large original files, small state files."""
import datetime as dt
import hashlib
import json
import os
import pathlib
import subprocess
import time
import urllib.error
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
UA = "public-records archive (+https://github.com/argtool27/public-records)"
DEADLINE = time.time() + 60 * float(os.environ.get("MINUTES", "45"))
PAUSE = float(os.environ.get("PAUSE", "2"))


class Stop(Exception):
    pass


def now():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def get(url, data=None, headers=None, timeout=120, pause=None, raw_opener=None):
    if time.time() > DEADLINE:
        raise Stop("time budget used")
    h = {"User-Agent": UA}
    h.update(headers or {})
    last = None
    for i in range(4):
        try:
            rq = urllib.request.Request(url, data=data, headers=h)
            op = raw_opener.open if raw_opener else urllib.request.urlopen
            with op(rq, timeout=timeout) as r:
                b = r.read()
            time.sleep(PAUSE if pause is None else pause)
            return b
        except urllib.error.HTTPError as e:
            last = e
            if e.code == 429 or e.code == 503:
                time.sleep(120)
                continue
            if e.code in (400, 401, 403, 404, 410):
                raise
            time.sleep(10 * (i + 1))
        except Exception as e:
            last = e
            time.sleep(10 * (i + 1))
    if isinstance(last, urllib.error.HTTPError) and last.code == 429:
        raise Stop("site asked us to slow down repeatedly")
    raise RuntimeError(f"{url[:160]}: {last}")


def download(url, path, headers=None, timeout=600):
    """Stream a large file to disk; returns sha256."""
    if time.time() > DEADLINE:
        raise Stop("time budget used")
    h = {"User-Agent": UA}
    h.update(headers or {})
    sha = hashlib.sha256()
    with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=timeout) as r, open(path, "wb") as fh:
        while True:
            chunk = r.read(1 << 20)
            if not chunk:
                break
            sha.update(chunk)
            fh.write(chunk)
    time.sleep(PAUSE)
    return sha.hexdigest()


def store_release(tag, title, path, notes="Original files as published by the source."):
    """Upload an original file as a release asset (kept forever, outside the git history)."""
    env = dict(os.environ)
    if not env.get("GH_TOKEN"):
        return False
    if subprocess.run(["gh", "release", "view", tag], capture_output=True, env=env).returncode != 0:
        subprocess.run(["gh", "release", "create", tag, "--title", title, "--notes", notes], capture_output=True, env=env)
    for attempt in range(6):  # parallel jobs uploading to one release can collide, and GitHub answers "release not found" for a while: retry
        r = subprocess.run(["gh", "release", "upload", tag, str(path)], capture_output=True, env=env)
        ok = r.returncode == 0 or b"already exists" in r.stderr
        if ok:
            break
        print("upload failed, retrying:", r.stderr[:200])
        __import__("time").sleep(30 * (attempt + 1))
    try:
        import b2
        b2.upload(str(path), f"public-records/{tag}/{pathlib.Path(path).name}")
    except Exception as e:
        print("B2 copy skipped:", str(e)[:160])
    return ok


def load(path, default):
    p = DATA / path
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else default


def save(path, obj):
    p = DATA / path
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
