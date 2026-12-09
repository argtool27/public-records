"""Print the header and first rows of each collected open-data file (manual run)."""
import csv
import io
import json
import subprocess
import sys
import zipfile

for tag in ["cl_infolobby-files", "br_eagendas-files"]:
    r = subprocess.run(["gh", "release", "view", tag, "--json", "assets"], capture_output=True, text=True)
    for a in json.loads(r.stdout or "{}").get("assets", []):
        url = a["url"]
        try:
            if a["name"].endswith(".zip"):
                subprocess.run(["curl", "-sL", "-o", "/tmp/z.zip", url], check=True)
                z = zipfile.ZipFile("/tmp/z.zip")
                for n in z.namelist()[:6]:
                    with z.open(n) as fh:
                        head = fh.read(3000).decode("utf-8", "replace")
                    print("ZIP", a["name"], n, z.getinfo(n).file_size, "::", head[:1200].replace("\n", " ⏎ "))
            else:
                head = subprocess.run(["bash", "-c", f"curl -sL '{url}' | head -c 3000"], capture_output=True).stdout.decode("utf-8", "replace")
                print("CSV", a["name"], a["size"], "::", head[:1500].replace("\n", " ⏎ "))
        except Exception as e:
            print("ERR", a["name"], e)
sys.exit(0)
