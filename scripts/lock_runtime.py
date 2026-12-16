"""Compile the API and Streamlit runtime requirements; training keeps uv.lock."""
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
PAIRS = (("requirements-api.in", "requirements-api.txt"),
         ("src/ui/requirements.in", "src/ui/requirements.txt"))


def main():
    for source, output in PAIRS:
        command = ["uv", "pip", "compile", source, "--python-version", "3.12",
                   "--python-platform", "x86_64-manylinux_2_28", "--generate-hashes",
                   "--no-annotate", "--no-header", "--output-file", output]
        result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
        if result.returncode:
            print(result.stderr, file=sys.stderr)
            return result.returncode
        target = ROOT / output
        target.write_text(f"# Generated from {source} by scripts/lock_runtime.py.\n"
                          + target.read_text())
        print(f"Updated {output}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
