"""Offline tests and a byte-for-byte rebuild from the checked-in snapshots."""
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from bundle import TOOLS, ROOT

if __name__ == "__main__":
    for name in TOOLS:
        print(name, flush=True)
        subprocess.run([sys.executable,"-m","unittest","discover"],cwd=ROOT/name,check=True)
    subprocess.run(["node","score.test.js"],cwd=ROOT/"forecast-duel",check=True)
    subprocess.run([sys.executable,"sensitivity.py"],cwd=ROOT/"forecast-duel",check=True)
    with TemporaryDirectory() as tmp:
        path = Path(tmp)
        shutil.copyfile(ROOT / "bundle.py", path / "bundle.py")
        for name in TOOLS:
            shutil.copytree(ROOT / name, path / name,
                            ignore=shutil.ignore_patterns(".git",".cache","__pycache__","index.html"))
        subprocess.run([sys.executable,"bundle.py"],cwd=path,check=True)
        for directory in [*TOOLS, "."]:
            page = Path(directory) / "index.html"
            if (path / page).read_bytes() != (ROOT / page).read_bytes():
                raise SystemExit(f"Stale output {page}. Run python3 bundle.py")
        for doc in [ROOT / "README.md", *path.rglob("*.md")]:
            for ref in re.findall(r"\]\(([^)]+)\)",doc.read_text(encoding="utf-8")):
                if ref.startswith(("https://","http://")):
                    continue
                local = ref.split("#")[0].split("?")[0]
                if not (doc.parent / local).exists():
                    raise SystemExit(f"Missing reference {ref} in {doc.name}")
    print("All four HTML files and all local documentation links verified.")
