"""Use one verifier bytecode for valid and fully recomputed invalid witnesses."""
import hashlib
import json
import subprocess
import sys
from full_guest import build
from test_guests import ROOT, RESULTS, check

FIXED = "--fixed" in sys.argv[1:]
PREPARED = FIXED or "--prepared-key" in sys.argv[1:]
BASE = "full-fixed" if FIXED else ("full-prepared-key" if PREPARED else "full-paired")


def mutation(position, index):
    def change(pk, message, signature):
        parts = [bytearray(pk), bytearray(message), bytearray(signature)]
        parts[position][index] ^= 1
        return tuple(map(bytes, parts))
    return change


def invalid_vector(label, change):
    name = f"{BASE}-negative-{label}"
    build("kat", name, change, prepared_prg=PREPARED, checked_key=PREPARED,
          balanced_bounds=FIXED, fixed_tables=FIXED)
    original = (ROOT / f"guest/{BASE}-kat.py").read_bytes()
    current = (ROOT / f"guest/{name}.py").read_bytes()
    assert original == current, "negative test must use identical verifier source"
    path = ROOT / f"inputs/{name}.json"
    witness = json.loads(path.read_text())["witness"]
    prefix = ROOT / f"inputs/{name}"
    for stream, suffix in (("pk", "pk"), ("message", "message"), ("signature", "sig")):
        (ROOT / f"inputs/{name}.{suffix}.bin").write_bytes(bytes(map(int, witness[stream][0])))
    native = subprocess.run([str(ROOT / "build/native-control"), "once", str(prefix)], capture_output=True, text=True)
    assert native.returncode == 3 and "test,original,-1" in native.stdout, (label, native.stdout)
    (ROOT / f"logs/test-{name}.native").write_text(native.stdout + native.stderr)
    check(name, f"{BASE}-kat", path, False)
    diagnostic = (ROOT / f"logs/test-{name}.stderr").read_text()
    assert "Conflict" in diagnostic, diagnostic
    RESULTS[-1]["native_reject"] = True
    RESULTS[-1]["all_advice_recomputed"] = True
    RESULTS[-1]["same_source_sha256"] = hashlib.sha256(original).hexdigest()


def corrupt_advice(stream, index):
    data = json.loads((ROOT / f"inputs/{BASE}-kat.json").read_text())
    data["witness"][stream][0][index] = str(int(data["witness"][stream][0][index]) ^ 1)
    name = f"{BASE}-advice-{stream}-{index}"
    path = ROOT / f"inputs/{name}.json"
    path.write_text(json.dumps(data) + "\n")
    check(name, f"{BASE}-kat", path, False)


def main():
    for vector in ("kat", "independent"):
        name = f"{BASE}-{vector}"
        check(name, name, ROOT / f"inputs/{name}.json", True)
    for label, position, index in (("message", 1, 0), ("pk-input", 0, 0),
                                   ("pk-output", 0, 16), ("signature", 2, 0),
                                   ("signature-a1", 2, 1814)):
        invalid_vector(label, mutation(position, index))
    for stream, index in (("qraw", 0), ("qraw", 10799), ("v_tilde", 63), ("a0_tilde", 15)):
        corrupt_advice(stream, index)


if __name__ == "__main__":
    try:
        main()
    finally:
        report = "full-fixed-tests" if FIXED else ("full-prepared-key-tests" if PREPARED else "full-tests")
        (ROOT / f"out/{report}.json").write_text(json.dumps(RESULTS, indent=2) + "\n")
