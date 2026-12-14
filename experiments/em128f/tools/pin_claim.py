"""Identify the bytecode and independently recompute its public statement."""
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def main():
    source = ROOT / "guest/full-fixed-kat.py"
    input_path = ROOT / "inputs/full-fixed-kat.json"
    command = [str(ROOT / "target/release/identify-claim"), str(source), str(input_path)]
    result = json.loads(subprocess.check_output(command, text=True))
    pk, message, signature = [(ROOT / f"inputs/kat.{part}.bin").read_bytes()
                              for part in ("pk", "message", "sig")]
    tag = b"FAEST-EM-128f-v3:verification\0" + len(message).to_bytes(8, "little")
    expected = hashlib.shake_128(tag + pk + message + signature).digest(32).hex()
    if result["public_input_hex"] != expected:
        raise AssertionError("claim does not match the expected public key, message and signature")
    result.update(expected_statement_matches=True, scheme="FAEST-EM-128f-v3", message_bytes=len(message),
                  source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                  input_json_sha256=hashlib.sha256(input_path.read_bytes()).hexdigest())
    (ROOT / "out/full-fixed-kat.claim.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
