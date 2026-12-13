import subprocess
import sys
from pathlib import Path

root = Path(__file__).resolve().parent
py = sys.executable

def capture(label, commands):
    parts = [f"=== {label} ===\n"]
    for args in commands:
        command = [py, "pipeline.py", *args]
        parts.append("$ " + " ".join(command) + "\n")
        p = subprocess.run(command, cwd=root, capture_output=True, text=True)
        parts.append(p.stdout)
        if p.stderr:
            parts.append("[stderr]\n" + p.stderr)
        parts.append(f"[exit code: {p.returncode}]\n")
        if (root / "log.log").exists():
            parts.append("--- log.log ---\n" + (root / "log.log").read_text(encoding="utf-8") + "\n")
    scenario = label.split()[1]
    out = root / "hasil" / f"skenario_{scenario}.txt"
    out.parent.mkdir(exist_ok=True)
    out.write_text("".join(parts), encoding="utf-8")
    print(f"{out.name}: {out.stat().st_size} bytes")

capture("Skenario A - Pipeline normal", [["--mode", "upsert", "--reset"]])
capture("Skenario B - Transform gagal permanen", [["--gagal-transform", "--mode", "upsert", "--reset"]])
capture("Skenario C - INSERT biasa dua kali", [["--mode", "insert", "--reset"], ["--mode", "insert"]])
capture("Skenario D - UPSERT dua kali", [["--mode", "upsert", "--reset"], ["--mode", "upsert"]])
