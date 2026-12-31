from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def run_cli(*args, cwd=ROOT):
    return subprocess.run([sys.executable, "-B", str(ROOT / "truesince"), *args], cwd=cwd,
                          capture_output=True, text=True, timeout=180)
