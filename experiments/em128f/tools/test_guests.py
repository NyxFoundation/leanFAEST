"""Functional tests against identical guest source with adversarial witness changes."""
import json
import pathlib
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[1]
RESULTS = []


def check(name, guest, input_file, accepted, mode="exec", proof=None):
    command = [str(ROOT / "target/release/faest-run"), mode,
               str(ROOT / "guest" / f"{guest}.py"), str(input_file)]
    if proof:
        command.append(str(proof))
    started = time.monotonic_ns()
    run = subprocess.run(command, capture_output=True, text=True, timeout=120)
    (ROOT / "logs" / f"test-{name}.stdout").write_text(run.stdout)
    (ROOT / "logs" / f"test-{name}.stderr").write_text(run.stderr)
    passed = (run.returncode == 0) == accepted
    if not accepted and mode == "exec":
        passed = passed and "guest execution rejected:" in run.stderr
    RESULTS.append({"test": name, "expected_accept": accepted, "exit_code": run.returncode,
                    "passed": passed, "elapsed_ns": time.monotonic_ns() - started})
    if not passed:
        raise AssertionError(f"unexpected result: {name}")


def mutation(name, stream, position, transform):
    guest = "prefix-kat"
    data = json.loads((ROOT / "inputs/prefix-kat.json").read_text())
    entry = data["witness"][stream][0]
    entry[position] = str(transform(int(entry[position])))
    path = ROOT / f"inputs/negative-{name}.json"
    path.write_text(json.dumps(data) + "\n")
    check(name, guest, path, False)


def rebind_invalid_signature():
    # A prefix is intentionally not a signature verifier: a modified signature can
    # get a fresh commitment and still satisfy this partial relation.
    sig = (ROOT / "inputs/kat.sig.bin").read_bytes()
    corrupted = bytes([sig[0] ^ 1]) + sig[1:]
    import hashlib
    data = json.loads((ROOT / "inputs/prefix-kat.json").read_text())
    data["witness"]["signature"][0][0] = str(corrupted[0])
    pk = (ROOT / "inputs/kat.pk.bin").read_bytes()
    message = (ROOT / "inputs/kat.message.bin").read_bytes()
    mu = bytes(map(int, data["witness"]["mu"][0]))
    iv = bytes(map(int, data["witness"]["iv"][0]))
    tag = b"FAEST-EM-128f-v3:prefix-only\x00" + len(message).to_bytes(8, "little")
    digest = hashlib.shake_128(tag + pk + message + corrupted + mu + iv).digest(32)
    data["witness"]["commitment"] = [[str(v) for v in digest]]
    data["public_input"] = [str(int.from_bytes(digest[i:i + 16], "little")) for i in (0, 16)]
    path = ROOT / "inputs/diagnostic-invalid-signature-rebound.json"
    path.write_text(json.dumps(data) + "\n")
    check("invalid-signature-rebound-prefix-accepts", "prefix-kat", path, True)


def main():
    for length in (0, 1, 166, 167, 168, 169, 335, 336):
        name = f"shake-{length}-337"
        check(name, name, ROOT / f"inputs/{name}.json", True)
    check("keccak-all-lanes", "keccak-all-lanes", ROOT / "inputs/keccak-all-lanes.json", True)
    for position in (0, 127, 128, 135, 136, 151, 152, 167, 168, 183, 184, 199):
        data = json.loads((ROOT / "inputs/keccak-all-lanes.json").read_text())
        entry = data["witness"]["state_output"][0]
        entry[position] = str(int(entry[position]) ^ 1)
        path = ROOT / f"inputs/negative-keccak-lane-{position}.json"
        path.write_text(json.dumps(data) + "\n")
        check(f"keccak-lane-{position}", "keccak-all-lanes", path, False)
    for vector in ("kat", "independent"):
        name = f"prefix-{vector}"
        check(name, name, ROOT / f"inputs/{name}.json", True)
    for stream, position in (("message", 0), ("pk", 0), ("pk", 16), ("signature", 0),
                             ("signature", 4150), ("mu", 0), ("mu", 31), ("iv", 15),
                             ("commitment", 31)):
        mutation(f"{stream}-{position}", stream, position, lambda v: v ^ 1)
    mutation("byte-overflow", "signature", 0, lambda _: 256)
    mutation("byte-high-limb", "signature", 0, lambda _: 1 << 64)
    data = json.loads((ROOT / "inputs/prefix-kat.json").read_text())
    data["witness"]["signature"][0].pop()
    path = ROOT / "inputs/negative-short-signature.json"
    path.write_text(json.dumps(data) + "\n")
    check("short-signature", "prefix-kat", path, False)
    rebind_invalid_signature()
    if "--exec-only" in sys.argv[1:]:
        return
    check("standalone-proof", "prefix-kat", ROOT / "inputs/prefix-kat.json", True,
          "check", ROOT / "out/prefix-kat.proof")
    check("proof-wrong-pi", "prefix-kat", ROOT / "inputs/diagnostic-invalid-signature-rebound.json",
          False, "check", ROOT / "out/prefix-kat.proof")
    proof = (ROOT / "out/prefix-kat.proof").read_bytes()
    corrupt = ROOT / "out/prefix-kat-corrupted.proof"
    corrupt.write_bytes(proof[:100] + bytes([proof[100] ^ 1]) + proof[101:])
    check("corrupted-proof", "prefix-kat", ROOT / "inputs/prefix-kat.json", False, "check", corrupt)


if __name__ == "__main__":
    try:
        main()
    finally:
        (ROOT / "out/guest-tests.json").write_text(json.dumps(RESULTS, indent=2) + "\n")
