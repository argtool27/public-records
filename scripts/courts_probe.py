"""Manual probe (round 9): US DOJ FCPA case pages (released plea agreements, DPAs, charging documents), robots.txt. Read-only."""
import re
import time
import urllib.request

UA = "public-records archive (+https://github.com/argtool27/public-records)"


def g(u, n=2000000):
    time.sleep(2)
    r = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=60)
    return r.status, r.read(n).decode("utf-8", "replace")


for u in ("https://www.justice.gov/robots.txt",
          "https://www.justice.gov/criminal/criminal-fraud/related-enforcement-actions",
          "https://www.justice.gov/criminal/criminal-fraud/case/odebrecht-sa",
          "https://www.justice.gov/criminal/criminal-fraud/case/united-states-v-odebrecht-sa",
          "https://www.justice.gov/criminal/criminal-fraud/case/petroleo-brasileiro-sa-petrobras"):
    try:
        s, t = g(u)
        print("==", u, s, len(t))
        if u.endswith("robots.txt"):
            print(re.sub(r"\s+", " ", t)[:700]); continue
        ls = re.findall(r'<a[^>]+href="([^"#]+)"[^>]*>(.*?)</a>', t, re.S)
        keep = [(h, re.sub(r"<[^>]+>|\s+", " ", x).strip()[:70]) for h, x in ls if re.search(r"/case/|/file/|/dl|\.pdf|page=", h)]
        print("   ", len(keep), keep[:30])
    except Exception as e:
        print("==", u, "ERROR", str(e)[:150])
