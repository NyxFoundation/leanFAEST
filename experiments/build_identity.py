"""Record, or check, the build identity of a leanFAEST experiment build.

The identity ties a measurement to the exact code generation that produced it:
profile, RUSTFLAGS, compiler, the CPU features the compiler enabled, the build host
CPU, the pinned dependency revision and the SHA-256 of each named binary.

  python3 build_identity.py record [--output FILE] [BINARY ...]
  python3 build_identity.py check-build TARGET_DIR  # cargo's fingerprints show the flags
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys

PROFILES = {"generic": "-C target-cpu=x86-64", "native": "-C target-cpu=native"}
PIN = "05d8a464e96ee79132fdfc3ca9323ea6b427f76f"


def profile():
    name = os.environ.get("LEANFAEST_BUILD")
    if name not in PROFILES or os.environ.get("RUSTFLAGS") != PROFILES[name]:
        sys.exit("build flags are not explicit: run `. experiments/buildflags.sh "
                 "[generic|native]` in this shell first")
    return name


def cpu_model():
    for line in Path("/proc/cpuinfo").read_text().splitlines():
        if line.startswith("model name"):
            return line.split(":", 1)[1].strip()
    return platform.processor()


def enabled_features():
    out = subprocess.check_output(["rustc", "--print", "cfg", *os.environ["RUSTFLAGS"].split()],
                                  text=True)
    return sorted(re.findall(r'target_feature="([^"]+)"', out))


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def identity(binaries):
    name = profile()
    return {
        "build_profile": name, "rustflags": os.environ["RUSTFLAGS"],
        "cargo_target_dir": os.environ.get("CARGO_TARGET_DIR"),
        "rustc": subprocess.check_output(["rustc", "-vV"], text=True).strip().splitlines(),
        "enabled_target_features": enabled_features(), "build_host_cpu": cpu_model(),
        "build_host_platform": platform.platform(), "leanvm_revision": PIN,
        "leanvm_config_toml_applies": False,
        "binary_sha256": {str(Path(b)): sha256(b) for b in binaries},
    }


def check_build(target_dir):
    """Cargo's own fingerprints must record exactly the profile's RUSTFLAGS everywhere."""
    name = profile()
    expected = PROFILES[name].split()
    seen = {}
    for path in Path(target_dir).rglob("fingerprint/*.json"):
        match = re.search(r'"rustflags":(\[[^\]]*\])', path.read_text())
        if not match:
            continue
        flags = json.loads(match.group(1))
        if flags != expected:
            sys.exit(f"{path} was built with {flags}, expected {expected}")
        seen[re.sub(r"^(lib|bin)-", "", path.stem)] = flags
    wanted = ("stable_lean_vm_core", "stable_primitives", "verifier")
    missing = [crate for crate in wanted if crate not in seen]
    if missing:
        sys.exit(f"no fingerprint for {missing} under {target_dir}: nothing was built here")
    print(json.dumps({"build_profile": name, "rustflags": expected, "checked_units": len(seen),
                      "required_crates": list(wanted)}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    record = sub.add_parser("record")
    record.add_argument("--output", type=Path)
    record.add_argument("binaries", nargs="*")
    sub.add_parser("check-build").add_argument("target_dir")
    args = parser.parse_args()
    if args.command == "check-build":
        return check_build(args.target_dir)
    text = json.dumps(identity(args.binaries), indent=2) + "\n"
    if args.output:
        with args.output.open("x") as stream:
            stream.write(text)
    else:
        print(text, end="")


if __name__ == "__main__":
    main()
