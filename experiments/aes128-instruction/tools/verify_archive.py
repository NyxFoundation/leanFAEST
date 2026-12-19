"""Fast verification of the published AES128_ENC artifacts; generates no proof.

Runs, with the already built binaries ($CARGO_TARGET_DIR, default ./target):
  1. single-block proofs: archived opcode/paired proofs verify in a fresh process
     against their public key/block/ciphertext, and fail for a changed key, block,
     ciphertext or proof byte;
  2. full-signature execution: the archived KAT executes with the recorded cycle
     count, AES row counts and public-cell match for both guests, and every negative
     control rejects at the recorded VM site with the recorded fault;
  3. full-signature proof: the archived 343,440-byte proof verifies in a separate
     process against the expected public binding, and rejects under the mutated-
     signature binding and when one proof byte is changed.
Timings (*_ns) are never compared: only deterministic fields are asserted.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

EXPERIMENT = Path(__file__).resolve().parents[1]
BIN = Path(os.environ.get("CARGO_TARGET_DIR", EXPERIMENT / "target")) / "release"
KEY, BLOCK, CIPHER = ("000102030405060708090a0b0c0d0e0f", "00112233445566778899aabbccddeeff",
                      "69c4e0d86a7b0430d8cdb78070b4c55a")
SINGLE_PROOF_BYTES = {"opcode": 182832, "paired": 184960}
FULL_PROOF_SHA256 = "d423403401b0fdfb02b4c916b77be38c93158b6df4b37c546b62116fc46c4a59"
FULL_PROOF_BYTES = 343440
TIMING = ("_ns",)
EXEC_CASES = ("original", "rebound", "wrong-public-0", "wrong-public-1")


def run(command, timeout):
    env = {**os.environ, "RAYON_NUM_THREADS": "1"}
    result = subprocess.run([str(c) for c in command], cwd=EXPERIMENT, env=env, timeout=timeout,
                            capture_output=True, text=True)
    records = [json.loads(line) for line in result.stdout.splitlines() if line.startswith("{")]
    return result.returncode, records


def flipped(text):
    return text[:-1] + ("0" if text[-1] != "0" else "1")


def tampered(path, directory):
    data = bytearray(path.read_bytes())
    data[len(data) // 2] ^= 1
    destination = Path(directory) / "tampered.proof"
    destination.write_bytes(data)
    return destination


def single_block():
    for variant, size in SINGLE_PROOF_BYTES.items():
        proof = EXPERIMENT / f"evidence/{variant}.proof.bin"
        assert proof.stat().st_size == size, variant
        binary = BIN / "aes128-instruction-experiment"
        code, records = run([binary, "check", variant, KEY, BLOCK, CIPHER, proof], 120)
        assert code == 0 and records[-1]["verification"] == "accepted", variant
        with tempfile.TemporaryDirectory() as directory:
            wrong = {"key": (flipped(KEY), BLOCK, CIPHER), "block": (KEY, flipped(BLOCK), CIPHER),
                     "ciphertext": (KEY, BLOCK, flipped(CIPHER))}
            for name, statement in wrong.items():
                code, _ = run([binary, "check", variant, *statement, proof], 120)
                assert code != 0, f"{variant} proof accepted a changed {name}"
            code, _ = run([binary, "check", variant, KEY, BLOCK, CIPHER, tampered(proof, directory)], 120)
            assert code != 0, f"{variant} accepted a changed proof byte"
        print(f"single-block {variant}: archived proof accepted; 4 negative controls rejected", flush=True)


def deterministic(record):
    return {k: v for k, v in record.items() if not k.endswith(TIMING)}


def full_execution():
    evidence = EXPERIMENT / "full-exec/evidence"
    for case in EXEC_CASES:
        for variant, guest in (("paired", "original"), ("opcode", "opcode")):
            archived = [json.loads(line) for line in
                        (evidence / f"full-ab-{variant}-{case}.stdout").read_text().splitlines()]
            expected = "accept" if case == "original" else "reject"
            code, records = run([BIN / "full_faest_exec", f"full-exec/generated/{guest}.py",
                                 f"full-exec/generated/{case}.json", expected], 300)
            assert code == 0, f"{variant}/{case}: unexpected guest outcome"
            assert len(records) == 2 == len(archived), f"{variant}/{case}: record count"
            for now, then in zip(records, archived):
                for field in ("compile_ns", "witness_load_ns", "execution_ns"):
                    now.pop(field, None), then.pop(field, None)
                assert now == then, f"{variant}/{case}: {now} != archived {then}"
            outcome = records[1]
            detail = (f"{outcome['cycles']:,} cycles, {outcome['dynamic_aes128_enc']:,} AES128_ENC"
                      if outcome["accepted"] else f"rejected at {outcome['site']}")
            print(f"full execution {variant}/{case}: {detail}", flush=True)


def full_proof():
    proof = EXPERIMENT / "full-proof/evidence/prove-32g.proof"
    assert proof.stat().st_size == FULL_PROOF_BYTES
    assert hashlib.sha256(proof.read_bytes()).hexdigest() == FULL_PROOF_SHA256
    guest, original, rebound = (EXPERIMENT / f"full-exec/generated/{n}" for n in
                                ("opcode.py", "original.json", "rebound.json"))
    harness = BIN / "full-faest-proof-measurement"
    code, records = run([harness, "check", guest, original, proof], 600)
    assert code == 0 and records[-1]["accepted"] is True, "archived full proof rejected"
    seconds = records[-1]["verification_ns"] / 1e9  # informational: depends on build and host
    code, records = run([harness, "reject-proof", guest, rebound, proof], 600)
    assert code == 0 and records[-1]["accepted"] is False, "proof accepted a mutated binding"
    with tempfile.TemporaryDirectory() as directory:
        code, records = run([harness, "check", guest, original, tampered(proof, directory)], 600)
        assert code != 0 and records[-1]["accepted"] is False, "tampered proof accepted"
    print(f"full proof {FULL_PROOF_BYTES:,} bytes: accepted for the expected binding; rejected for "
          "the mutated-signature binding and a changed proof byte "
          f"(verification {seconds:.3f} s on this host, {os.environ.get('LEANFAEST_BUILD')} "
          "build; informational, not asserted)", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("parts", nargs="*", choices=["single-block", "full-execution", "full-proof"])
    steps = {"single-block": single_block, "full-execution": full_execution, "full-proof": full_proof}
    for name in parser.parse_args().parts or steps:
        steps[name]()
    print(json.dumps({"result": "passed", "build_profile": os.environ.get("LEANFAEST_BUILD")}))


if __name__ == "__main__":
    sys.exit(main())
