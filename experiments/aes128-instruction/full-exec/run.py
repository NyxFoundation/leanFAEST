"""Run full original, rebound signature and public binding controls, serially."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parent
EXPERIMENT = ROOT.parent


def run(variant, case, evidence):
    label = f"full-ab-{variant}-{case}"
    expected = "accept" if case == "original" else "reject"
    guest = "original" if variant == "paired" else "opcode"
    profile = evidence / f"{label}.profile"
    if profile.exists():
        raise ValueError("use a fresh evidence directory; preserve prior measurements")
    command = ["systemd-run", "--user", "--wait", "--pipe",
               "-p", "MemoryMax=8G", "-p", "MemorySwapMax=0",
               "-p", "RuntimeMaxSec=120", "-p", "OOMPolicy=continue",
               f"--working-directory={EXPERIMENT}", "--setenv=RAYON_NUM_THREADS=1",
               "--setenv=DBG_PROF=1", f"--setenv=DBG_PROF_DUMP={profile}",
               f"--setenv=PATH={os.environ['PATH']}",
               "python3", "tools/measure.py", label,
               "target/release/full_faest_exec", f"full-exec/generated/{guest}.py",
               f"full-exec/generated/{case}.json", expected]
    with (evidence / f"{label}.command.json").open("w") as output:
        json.dump(command, output, indent=2)
    result = subprocess.run(command, cwd=EXPERIMENT, capture_output=True, text=True)
    (evidence / f"{label}.systemd.txt").write_text(result.stdout + result.stderr)
    for directory, suffix in (("out", "resources.json"), ("logs", "stdout"), ("logs", "stderr")):
        shutil.copyfile(EXPERIMENT / directory / f"{label}.{suffix}",
                        evidence / f"{label}.{suffix}")
    if result.returncode:
        raise RuntimeError(f"{label} failed; inspect saved logs")
    print(label, "completed", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", type=Path, required=True)
    evidence = parser.parse_args().evidence.resolve()
    if evidence.exists() and any(evidence.iterdir()):
        raise ValueError("use an empty evidence directory; preserve prior measurements")
    evidence.mkdir(exist_ok=True)
    for case in ("original", "rebound", "wrong-public-0", "wrong-public-1"):
        for variant in ("paired", "opcode"):
            run(variant, case, evidence)


if __name__ == "__main__":
    main()
