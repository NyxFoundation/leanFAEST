"""Verify the archived partial root and reject changed statements; never prove."""
import hashlib
import json
from pathlib import Path
import subprocess
import time

ROOT = Path(__file__).resolve().parents[1]
BINDING = "fb0e121a0ca310ff3254935ec514098df1dc10d6e830dcfbad700549e878f825"


def check(name, proof, binding=BINDING, start=34, end=38, accept=False):
    started = time.monotonic_ns()
    result = subprocess.run([str(ROOT / "target/release/boundary-run"), "check",
                             proof, binding, str(start), str(end)], cwd=ROOT,
                            capture_output=True, text=True, timeout=120)
    (ROOT / f"logs/{name}.stdout").write_text(result.stdout)
    (ROOT / f"logs/{name}.stderr").write_text(result.stderr)
    if result.returncode != (0 if accept else 1):
        raise AssertionError(f"unexpected partial verifier result: {name}")
    if accept:
        records = [json.loads(line) for line in result.stdout.splitlines() if line.startswith("{")]
        verified = next(row for row in records if row.get("kind") == "verification")
        assert verified["deferred_bytecode_evaluation"]
        assert verified["deferred_point_nonzero_coordinates"] == 23
        assert verified["final_envelope_bytes"] == 278696
        assert verified["public_input_hex"] == "4ca7af3c517445ed669b82ed7396dfce62c82721364d350194058d868c1ad6f4"
    return {"name": name, "accepted": accept, "exit_code": result.returncode,
            "elapsed_ns": time.monotonic_ns()-started, "full_signature": False}


def changed_binding(part):
    values = [(ROOT / f"inputs/kat.{name}.bin").read_bytes() for name in ("pk", "message", "sig")]
    value = values[part]
    values[part] = bytes([value[0] ^ 1]) + value[1:]
    tag = b"FAEST-EM-128f-v3:verification\0" + len(values[1]).to_bytes(8, "little")
    return hashlib.shake_128(tag+b"".join(values)).digest(32).hex()


def full_rejection():
    proof = (ROOT / "evidence/boundary-level2.proof").read_bytes()
    (ROOT / "out/published-partial.vmproof").write_bytes(proof[584:])
    started = time.monotonic_ns()
    result = subprocess.run([str(ROOT / "target/release/faest-run"), "check",
                             "guest/full-fixed-kat.py", "inputs/full-fixed-kat.json",
                             "out/published-partial.vmproof"], cwd=ROOT,
                            capture_output=True, text=True, timeout=120)
    (ROOT / "logs/published-full-rejection.stderr").write_text(result.stderr)
    assert result.returncode == 1, "original full verifier must reject the partial proof"
    return {"name": "published-full-verifier-rejection", "accepted": False,
            "exit_code": result.returncode, "elapsed_ns": time.monotonic_ns()-started}


def main():
    proof = "evidence/boundary-level2.proof"
    results = [check("published-partial-accept", proof, accept=True)]
    for part in range(3):
        results.append(check(f"published-partial-wrong-input-{part}", proof, changed_binding(part)))
    results.append(check("published-partial-incomplete", proof, start=0, end=72))
    results.append(check("published-partial-reordered", proof, start=38, end=34))
    data = bytearray((ROOT / proof).read_bytes())
    data[-1] ^= 1
    (ROOT / "out/corrupt-published.proof").write_bytes(data)
    results.append(check("published-partial-corrupt", "out/corrupt-published.proof"))
    results.append(full_rejection())
    (ROOT / "out/publication-proof-tests.json").write_text(json.dumps(results, indent=2)+"\n")
    print(json.dumps({"passed": len(results), "full_signature": False}))


if __name__ == "__main__":
    main()
