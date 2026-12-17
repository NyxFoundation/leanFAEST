"""Launch exactly one named bounded measurement; never retry or auto-escalate."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
EXPERIMENT = ROOT.parent
RUNS = {
    "inspect-paired": (8, 180, "inspect", "original.py", "original.json"),
    "inspect-opcode": (8, 180, "inspect", "opcode.py", "original.json"),
    "prove-8g": (8, 1800, "prove", "opcode.py", "original.json"),
    "prove-32g": (32, 3600, "prove", "opcode.py", "original.json"),
    "check": (8, 180, "check", "opcode.py", "original.json"),
    "reject-proof": (8, 180, "reject-proof", "opcode.py", "rebound.json"),
    "reject-exec": (8, 180, "reject-exec", "opcode.py", "rebound.json"),
}


def guard(name, evidence):
    if (evidence / f"{name}.command.json").exists():
        raise ValueError("named attempt already exists; no retries authorized")
    for path in evidence.glob("*.resources.json"):
        if json.loads(path.read_text())["status"] != "completed":
            raise ValueError("an unfinished measurement requires investigation")
    if name == "prove-32g":
        prior = json.loads((evidence / "prove-8g.resources.json").read_text())
        if not (prior["oom_kill"] > 0 or prior["timed_out"]):
            raise ValueError("escalation requires a resource stop on the 8 GiB rung")
        if not (evidence / "escalation.json").exists():
            raise ValueError("review and record useful stopping evidence before escalation")


def command_for(name, proof, evidence):
    gib, seconds, mode, guest, input_name = RUNS[name]
    child = [str(EXPERIMENT / "target/release/full-faest-proof-measurement"), mode,
             str(EXPERIMENT / "full-exec/generated" / guest),
             str(EXPERIMENT / "full-exec/generated" / input_name)]
    if mode in {"prove", "check", "reject-proof"}:
        child.append(str(proof))
    unit = f"faest-full-{name}-{os.getpid()}"
    command = ["systemd-run", "--user", "--wait", "--pipe", f"--unit={unit}",
               "-p", f"MemoryMax={gib}G", "-p", "MemorySwapMax=0",
               "-p", f"RuntimeMaxSec={seconds + 10}", "-p", "TimeoutStopSec=5",
               "-p", "OOMPolicy=continue", "-p", "KillMode=control-group",
               f"--working-directory={EXPERIMENT}", "--setenv=RAYON_NUM_THREADS=1",
               f"--setenv=PATH={os.environ['PATH']}", "python3", str(ROOT / "monitor.py"),
               str(evidence), name, str(seconds), *child]
    return command, unit


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=RUNS)
    parser.add_argument("--proof", type=Path)
    parser.add_argument("--evidence", type=Path, required=True,
                        help="fresh output directory; published stages cannot be overwritten")
    args = parser.parse_args()
    evidence = args.evidence.resolve()
    evidence.mkdir(parents=True, exist_ok=True)
    guard(args.stage, evidence)
    proof = args.proof or evidence / f"{args.stage}.proof"
    command, unit = command_for(args.stage, proof.resolve(), evidence)
    (evidence / f"{args.stage}.command.json").write_text(json.dumps(command, indent=2) + "\n")
    with (evidence / f"{args.stage}.systemd-run.txt").open("x") as output:
        result = subprocess.run(command, stdout=output, stderr=subprocess.STDOUT)
    properties = subprocess.run(["systemctl", "--user", "show", unit,
        "--property=Result,ExecMainCode,ExecMainStatus,MemoryPeak,MemorySwapPeak,MemoryMax,MemorySwapMax,OOMPolicy,RuntimeMaxUSec"],
        capture_output=True, text=True)
    (evidence / f"{args.stage}.systemd.txt").write_text(properties.stdout + properties.stderr)
    print(json.dumps({"stage": args.stage, "systemd_run_exit_code": result.returncode}))
    return result.returncode


if __name__ == "__main__":
    sys.exit(main())
