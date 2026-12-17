"""Check archived guest identities and save local measurement provenance."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess

ROOT = Path(__file__).resolve().parent
EXPERIMENT = ROOT.parent


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", type=Path, required=True)
    args = parser.parse_args()
    preparation = json.loads((EXPERIMENT / "full-exec/preparation.json").read_text())
    for name, expected in preparation["sha256"].items():
        assert digest(EXPERIMENT / "full-exec/generated" / name) == expected, name
    paths = [EXPERIMENT / "patches/manifest.json", EXPERIMENT / ".deps/provenance.json",
             EXPERIMENT / "target/release/full-faest-proof-measurement",
             ROOT / "harness/Cargo.toml", ROOT / "harness/Cargo.lock",
             ROOT / "harness/src/main.rs", ROOT / "harness/src/shape.rs",
             ROOT / "run.py", ROOT / "monitor.py", ROOT / "PLAN.md"]
    inputs = EXPERIMENT.parent / "em128f/inputs"
    paths.extend(inputs / name for name in ["kat.sig.bin", "kat.pk.bin", "kat.message.bin"])
    cpu = next(line.split(":", 1)[1].strip() for line in Path("/proc/cpuinfo").read_text().splitlines()
               if line.startswith("model name"))
    result = {"hostname": platform.node(), "platform": platform.platform(), "cpu": cpu,
              "repository_head": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
              "rustc": subprocess.check_output(["rustc", "--version"], cwd=EXPERIMENT, text=True).strip(),
              "rustflags": os.environ.get("RUSTFLAGS"), "cargo_build_rustflags": os.environ.get("CARGO_BUILD_RUSTFLAGS"),
              "guest_preparation_matches_archive": True, "preparation": preparation,
              "vm_revision": "05d8a464e96ee79132fdfc3ca9323ea6b427f76f", "vm_patch_count": 21,
              "bootstrap_validation": "passed before build; no upstream or patched VM source edits",
              "sha256": {str(path.relative_to(EXPERIMENT.parent)): digest(path) for path in paths}}
    destination = args.evidence / "identity.json"
    with destination.open("x") as output:
        output.write(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"host": result["hostname"], "guest_hashes": "match", "head": result["repository_head"]}))


if __name__ == "__main__":
    main()
