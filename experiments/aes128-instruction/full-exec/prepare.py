"""Regenerate the historical full guest and change only its PRG implementation."""
import argparse
import difflib
import hashlib
import json
from pathlib import Path
import shutil
import sys

ROOT = Path(__file__).resolve().parent
EM = ROOT.parent.parent / "em128f"
SUPPORT = ("out/field-map.json", "build/ref/tables_128f.h",
           "vendor/faest/fields_constants.c", "vendor/faest/faest_aes.c.in")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def support(reference):
    expected = json.loads((ROOT / "support-sha256.json").read_text())
    for name in SUPPORT:
        source, destination = reference / name, EM / name
        assert sha(source) == expected[name], name
        destination.parent.mkdir(parents=True, exist_ok=True)
        if destination.exists():
            assert sha(destination) == expected[name], name
        else:
            shutil.copyfile(source, destination)


def mutation(pk, message, signature):
    changed = signature[:1814] + bytes([signature[1814] ^ 1]) + signature[1815:]
    return pk, message, changed


def binding(document):
    streams = document["witness"]
    pk, message, signature = (bytes(map(int, streams[name][0]))
                              for name in ("pk", "message", "signature"))
    data = b"FAEST-EM-128f-v3:verification\0" + len(message).to_bytes(8, "little")
    digest = hashlib.shake_128(data + pk + message + signature).digest(32)
    assert document["public_input"] == [str(int.from_bytes(digest[i:i + 16], "little"))
                                        for i in (0, 16)]
    return digest.hex()


def generate():
    sys.path.insert(0, str(EM / "tools"))
    from full_guest import build
    for name in ("guest", "out", "inputs"):
        (EM / name).mkdir(exist_ok=True)
    for label, mutate in (("original", None), ("rebound", mutation)):
        name = f"full-ab-{label}"
        build("kat", name, mutate=mutate, prepared_prg=True, checked_key=True,
              balanced_bounds=True, fixed_tables=True)
        shutil.copyfile(EM / f"guest/{name}.py", ROOT / "generated" / f"{label}.py")
        shutil.copyfile(EM / f"inputs/{name}.json", ROOT / "generated" / f"{label}.json")


def finish():
    generated = ROOT / "generated"
    baseline = (generated / "original.py").read_text()
    assert baseline == (generated / "rebound.py").read_text()
    historical = json.loads((EM / "evidence/full-fixed-kat.json").read_text())
    assert sha(generated / "original.py") == historical["source_sha256"]
    start = baseline.index("@inline\ndef prg_blocks(")
    end = baseline.index("def aes_tables(", start)
    opcode = baseline[:start] + (ROOT / "prg_opcode.py").read_text() + "\n\n" + baseline[end:]
    (generated / "opcode.py").write_text(opcode)
    patch = difflib.unified_diff(baseline.splitlines(True), opcode.splitlines(True),
                                fromfile="a/original.py", tofile="b/opcode.py")
    (ROOT / "guest.patch").write_text("".join(patch))
    documents = {name: json.loads((generated / f"{name}.json").read_text())
                 for name in ("original", "rebound")}
    bindings = {name: binding(document) for name, document in documents.items()}
    for half in (0, 1):
        invalid = json.loads(json.dumps(documents["original"]))
        invalid["public_input"][half] = str(int(invalid["public_input"][half]) ^ 1)
        (generated / f"wrong-public-{half}.json").write_text(json.dumps(invalid) + "\n")
    result = {"bindings": bindings, "signature_mutation": "signature[1814] ^= 1",
              "all_advice_recomputed": True, "same_source_for_rebound": True,
              "historical_source_sha256_matches": True,
              "sha256": {p.name: sha(p) for p in sorted(generated.iterdir())}}
    (ROOT / "preparation.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", type=Path, required=True)
    args = parser.parse_args()
    support(args.reference)
    (ROOT / "generated").mkdir(exist_ok=True)
    generate()
    finish()


if __name__ == "__main__":
    main()
