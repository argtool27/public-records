import subprocess
for tag, title in (("mx_padron-files", "Mexico: SAT import and export registers (padron lists)"),):
    r = subprocess.run(["gh", "release", "view", tag], capture_output=True, text=True)
    print("view", r.returncode, r.stderr[:200])
    if r.returncode:
        r = subprocess.run(["gh", "release", "create", tag, "--title", title, "--notes", "Original files as published by the source."], capture_output=True, text=True)
        print("create", r.returncode, r.stdout[:200], r.stderr[:500])
