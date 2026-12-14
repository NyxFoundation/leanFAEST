"""Regenerate checked advice and guests; do not generate a proof."""
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def script(name, *args):
    subprocess.run([sys.executable, f"tools/{name}.py", *args], cwd=ROOT, check=True)


def trace(vector):
    path = ROOT / f"out/trace-{vector}"
    if path.exists():
        if not (path / "chall_3_computed.bin").exists():
            raise ValueError("incomplete trace exists; use a fresh experiment copy")
        return
    path.mkdir()
    subprocess.run([str(ROOT / "build/trace-control"), "once", f"inputs/{vector}"],
                   cwd=ROOT, env={**os.environ, "FAEST_TRACE_DIR": str(path)}, check=True)


def main():
    for vector in ("kat", "independent"):
        trace(vector)
    for name in ("reference_check", "vole_reference", "em_reference"):
        script(name)
    result = subprocess.run([str(ROOT / "target/release/field-map")],
                            cwd=ROOT, capture_output=True, text=True, check=True)
    (ROOT / "out/field-map.json").write_text(json.dumps(json.loads(result.stdout), indent=2)+"\n")
    script("full_guest", "--variant", "fixed")
    script("boundary_guest")
    script("guest_shake")
    expected = json.loads((ROOT / "evidence/source-identifiers.json").read_text())
    import hashlib
    for name, value in expected.items():
        actual = hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
        if actual != value:
            raise ValueError(f"generated source differs from measured source: {name}")
    print(json.dumps({"generated_sources_match_measured_sources": True}))


if __name__ == "__main__":
    main()
