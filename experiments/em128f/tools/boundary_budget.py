"""Serial, durable guard for the approved 12-proof / 3600-second preflight."""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
LEDGER = ROOT / "out/boundary-budget.json"
MAX_NS = 3600 * 10**9
MAX_PROOFS = 12


def limits(ledger, command):
    if "prove" in command:
        raise RuntimeError("monolithic proving is outside the approved preflight")
    if any(row["status"] == "running" for row in ledger["runs"]):
        raise RuntimeError("an earlier measured stage has not settled")
    elapsed = sum(row["outer_elapsed_ns"] for row in ledger["runs"])
    proof = any(arg in ("leaf-prove", "node-prove") for arg in command)
    if proof and not any(arg.endswith("/boundary-run") for arg in command):
        raise RuntimeError("only the boundary candidate may use this proof budget")
    attempts = sum(row["proof_attempt"] for row in ledger["runs"])
    if attempts >= MAX_PROOFS or elapsed >= MAX_NS - 3 * 10**9:
        raise RuntimeError("approved proof-count or cumulative-time limit reached")
    return proof, min(900, (MAX_NS - elapsed - 2 * 10**9) // 10**9)


def save(ledger):
    LEDGER.write_text(json.dumps(ledger, indent=2) + "\n")


def fingerprints(command):
    paths = {ROOT / arg for arg in command if (ROOT / arg).is_file()}
    paths.add(ROOT / "guest/bavc-boundary-recursive.py")
    result = {}
    for path in sorted(paths):
        if path.is_file():
            with path.open("rb") as file:
                name = str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path)
                result[name] = hashlib.file_digest(file, "sha256").hexdigest()
    return result


def run(ledger, stage, command):
    proof, seconds = limits(ledger, command)
    if (ROOT / f"out/{stage}.resources.json").exists():
        raise RuntimeError("refusing to overwrite an existing measured stage")
    unit = f"faest-boundary-{time.monotonic_ns()}.service"
    invocation = ["systemd-run", "--user", "--wait", "--pipe", f"--unit={unit}",
                  "-p", "MemoryMax=8G", "-p", "MemorySwapMax=0", "-p", "OOMPolicy=continue",
                  "-p", f"RuntimeMaxSec={seconds}", f"--working-directory={ROOT}",
                  "--setenv=RAYON_NUM_THREADS=1", f"--setenv=PATH={os.environ['PATH']}",
                  sys.executable, "tools/measure.py", stage, *command]
    started = time.monotonic_ns()
    entry = {"stage": stage, "command": command, "proof_attempt": proof, "status": "running",
             "unit": unit, "runtime_max_seconds": seconds, "invocation": invocation,
             "input_sha256": fingerprints(command)}
    ledger["runs"].append(entry)
    save(ledger)
    with (ROOT / f"logs/{stage}.systemd").open("wb") as output:
        completed = subprocess.run(invocation, cwd=ROOT, stdout=output, stderr=subprocess.STDOUT)
    entry.update(status="settled", outer_elapsed_ns=time.monotonic_ns()-started,
                 exit_code=completed.returncode)
    resource = ROOT / f"out/{stage}.resources.json"
    if resource.exists():
        entry["resources"] = json.loads(resource.read_text())
    save(ledger)
    print(json.dumps({"stage": stage, "exit_code": completed.returncode,
                      "proof_attempts_used": sum(row["proof_attempt"] for row in ledger["runs"]),
                      "cumulative_outer_elapsed_ns": sum(row["outer_elapsed_ns"] for row in ledger["runs"])}))
    return completed.returncode


def main():
    stage, *command = sys.argv[1:]
    if not stage.replace("-", "").isalnum() or not command:
        raise ValueError("expected a safe stage name and command")
    with (ROOT / "out/boundary-budget.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        ledger = json.loads(LEDGER.read_text()) if LEDGER.exists() else {
            "authorization": "explicit local invocation; no inherited budget", "max_proof_attempts": MAX_PROOFS,
            "max_cumulative_measured_ns": MAX_NS, "clock": "monotonic_ns",
            "counting": "all wrapped setup, exec, proof and test process wall, including retries",
            "runs": []}
        return run(ledger, stage, command)


if __name__ == "__main__":
    raise SystemExit(main())
