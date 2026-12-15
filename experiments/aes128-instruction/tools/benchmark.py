"""Measure three serialized fresh-process proofs per variant with identical bounds."""
import hashlib
import json
import os
from pathlib import Path
import platform
import statistics
import subprocess

ROOT = Path(__file__).resolve().parents[1]
VECTOR = ["000102030405060708090a0b0c0d0e0f", "00112233445566778899aabbccddeeff",
          "69c4e0d86a7b0430d8cdb78070b4c55a"]
BIN = "target/release/aes128-instruction-experiment"


def bounded(stage, command):
    subprocess.run(["systemd-run", "--user", "--wait", "--pipe", "-p", "MemoryMax=8G",
                    "-p", "MemorySwapMax=0", "-p", "OOMPolicy=continue", "-p", "RuntimeMaxSec=900",
                    f"--working-directory={ROOT}", f"--setenv=PATH={os.environ['PATH']}",
                    "python3", "tools/measure.py", stage, *command], cwd=ROOT, check=True)
    resources = json.loads((ROOT / "out" / f"{stage}.resources.json").read_text())
    records = [json.loads(line) for line in (ROOT / "logs" / f"{stage}.stdout").read_text().splitlines()]
    return {"resources": resources, "records": records}


def summary(runs, variant):
    selected = [run for run in runs if run["variant"] == variant]
    proofs = [next(r for r in run["prove"]["records"] if r["kind"] == "proof") for run in selected]
    keys = ["proving_ns", "verification_ns", "proof_bytes", "steps", "stacked_claims"]
    result = {key: {"median": statistics.median(p[key] for p in proofs),
                    "min": min(p[key] for p in proofs), "max": max(p[key] for p in proofs)} for key in keys}
    for key in ["kernel_peak_process_rss_bytes", "cgroup_peak_bytes"]:
        values = [run["prove"]["resources"][key] for run in selected]
        result[key] = {"median": statistics.median(values), "min": min(values), "max": max(values)}
    return result


def main():
    for name in ["out", "logs"]:
        (ROOT / name).mkdir(exist_ok=True)
    cpu = next(line.split(":", 1)[1].strip() for line in Path("/proc/cpuinfo").read_text().splitlines()
               if line.startswith("model name"))
    result = {"host": {"platform": platform.platform(), "cpu": cpu,
                       "rustc": subprocess.check_output(["rustc", "-Vv"], cwd=ROOT, text=True)},
              "settings": {"threads": 1, "log_inv_rate": 1, "profile": "release, thin LTO, codegen-units=1",
                           "rustflags": os.environ.get("RUSTFLAGS", ""), "memory_max_bytes": 8 * 1024**3,
                           "swap_max_bytes": 0, "runtime_max_seconds": 900, "vector": VECTOR}, "runs": []}
    for repeat in range(1, 4):
        for variant in ["opcode", "paired"]:
            stage = f"{variant}-r{repeat}"
            proof = f"out/{stage}.proof.bin"
            run = {"variant": variant, "repeat": repeat,
                   "prove": bounded(stage, [BIN, "prove", variant, *VECTOR, proof]),
                   "check": bounded(f"{stage}-check", [BIN, "check", variant, *VECTOR, proof]),
                   "proof_sha256": hashlib.sha256((ROOT / proof).read_bytes()).hexdigest()}
            result["runs"].append(run)
            (ROOT / "out/benchmark.json").write_text(json.dumps(result, indent=2) + "\n")
    result["summary"] = {variant: summary(result["runs"], variant) for variant in ["opcode", "paired"]}
    (ROOT / "out/benchmark.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
