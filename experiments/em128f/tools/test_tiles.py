"""Validate recursive partial coverage with valid children and adversarial witnesses."""
import hashlib
import json
from pathlib import Path
import subprocess
import time

ROOT = Path(__file__).resolve().parents[1]
RUNNER = str(ROOT / "target/release/tile-run")
BINDING = "fb0e121a0ca310ff3254935ec514098df1dc10d6e830dcfbad700549e878f825"


def run(name, arguments, accept, guest_rejection=False):
    started = time.monotonic_ns()
    result = subprocess.run(arguments, cwd=ROOT, capture_output=True, text=True)
    (ROOT / f"logs/{name}.stdout").write_text(result.stdout)
    (ROOT / f"logs/{name}.stderr").write_text(result.stderr)
    passed = result.returncode == (0 if accept else 1)
    if guest_rejection:
        passed = passed and "guest execution rejected:" in result.stderr
    record = {"test": name, "expected_accept": accept, "exit_code": result.returncode,
              "passed": passed, "elapsed_ns": time.monotonic_ns()-started,
              "rejection_inside_guest_required": guest_rejection}
    if not passed:
        raise AssertionError(json.dumps(record) + "\n" + result.stderr[-1000:])
    return record


def node_case(name, left, right):
    return run(name, [RUNNER, "node-exec", f"out/{left}.proof", f"out/{right}.proof", f"out/{name}"], False, True)


def package_case(name, edit):
    package = json.loads((ROOT / "out/bavc-two-root.witness.json").read_text())
    edit(package)
    path = ROOT / f"inputs/{name}.json"
    path.write_text(json.dumps(package) + "\n")
    return run(name, [RUNNER, "witness-exec", str(path)], False, True)


def check_case(name, expected, end=2, proof="out/bavc-two-root.proof"):
    return run(name, [RUNNER, "check", proof, expected, "0", str(end)], False)


def changed_binding(part):
    values = [(ROOT / f"inputs/kat.{name}.bin").read_bytes() for name in ("pk", "message", "sig")]
    values[part] = bytes([values[part][0] ^ 1]) + values[part][1:]
    tag = b"FAEST-EM-128f-v3:verification\0" + len(values[1]).to_bytes(8, "little")
    return hashlib.shake_128(tag + b"".join(values)).digest(32).hex()


def mutate_scalar(package):
    stream = package["witness"]["stream"][0]
    stream[0] = str(int(stream[0]) ^ 1)


def main():
    records = []
    records.append(run("tile-root-positive-final", [RUNNER, "check", "out/bavc-two-root.proof", BINDING, "0", "2"], True))
    records.append(run("tile-root-positive-exec", [RUNNER, "node-exec", "out/bavc-tile-0.proof", "out/bavc-tile-1.proof", "out/tile-root-positive-exec"], True))
    records.append(node_case("tile-root-reordered", "bavc-tile-1", "bavc-tile-0"))
    records.append(node_case("tile-root-mixed-message", "bavc-tile-0", "bavc-tile-mixed-message-1"))
    records.append(node_case("tile-root-changed-boundary", "bavc-tile-0", "bavc-tile-boundary-1"))
    records.append(package_case("tile-root-missing-child-proof", lambda p: p["witness"]["stream"].pop()))
    records.append(package_case("tile-root-invalid-child-proof-scalar", mutate_scalar))
    for part, name in enumerate(("pk", "message", "signature")):
        records.append(check_case(f"tile-root-wrong-expected-{name}", changed_binding(part)))
    records.append(check_case("tile-root-incomplete-coverage", BINDING, 36))
    corrupt = bytearray((ROOT / "out/bavc-two-root.proof").read_bytes())
    corrupt[-1] ^= 1
    (ROOT / "out/tile-root-corrupt.proof").write_bytes(corrupt)
    records.append(check_case("tile-root-corrupted-proof", BINDING, proof="out/tile-root-corrupt.proof"))
    records.append(run("tile-root-full-signature-verifier", [str(ROOT / "target/release/faest-run"), "check", "guest/full-fixed-kat.py", "inputs/full-fixed-kat.json", "out/bavc-two-root.vmproof"], False))
    expected = json.loads((ROOT / "out/bavc-two-root.witness.json").read_text())
    rebuilt = json.loads((ROOT / "out/tile-root-positive-exec.witness.json").read_text())
    if expected != rebuilt:
        raise AssertionError("refactored host produced different honest recursive witness")
    (ROOT / "out/tile-tests.json").write_text(json.dumps(records, indent=2) + "\n")
    print(json.dumps({"passed": len(records), "scope": "partial_BAVC_recursive_two_tile", "full_signature": False}))


if __name__ == "__main__":
    main()
