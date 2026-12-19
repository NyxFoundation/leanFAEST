"""Record, or check, the build identity of a leanFAEST experiment build.

The identity ties a measurement to the exact code generation that produced it:
profile, RUSTFLAGS, compiler, the CPU features the compiler enabled, the build host
CPU, the pinned dependency revision and the SHA-256 of each named binary.

  python3 build_identity.py record [--output FILE] [BINARY ...]
  python3 build_identity.py check-log BUILD_LOG     # flags really reached rustc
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


def check_log(path):
    """A verbose cargo log must show the profile's flag on the leanVM crates."""
    name = profile()
    flag = PROFILES[name].split()[-1]
    log = Path(path).read_text()
    wanted = ("stable_lean_vm_core", "stable_primitives", "verifier")
    for crate in wanted:
        lines = [l for l in log.splitlines() if f"--crate-name {crate} " in l and "Running" in l]
        if not lines:
            sys.exit(f"no rustc invocation for {crate}: build with `cargo build -v` from clean")
        if not all(flag in l for l in lines):
            sys.exit(f"{crate} was not compiled with {flag}")
    other = [v for k, v in PROFILES.items() if k != name][0].split()[-1]
    if other in log:
        sys.exit(f"log also contains the other profile's flag {other}")
    print(json.dumps({"build_profile": name, "checked_crates": list(wanted), "flag": flag}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    record = sub.add_parser("record")
    record.add_argument("--output", type=Path)
    record.add_argument("binaries", nargs="*")
    sub.add_parser("check-log").add_argument("log")
    args = parser.parse_args()
    if args.command == "check-log":
        return check_log(args.log)
    text = json.dumps(identity(args.binaries), indent=2) + "\n"
    if args.output:
        with args.output.open("x") as stream:
            stream.write(text)
    else:
        print(text, end="")


if __name__ == "__main__":
    main()
