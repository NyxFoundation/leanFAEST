"""Valid partial transitions whose composition must reject mixed or discontinuous inputs."""
import hashlib
import json
from pathlib import Path

from reference_check import openings, prg
from tile_guest import ROOT, gpow, leaf_body, native_states, source


def advance(signature, iv, before):
    _, roots, hidden = openings(signature)
    nodes = [int(word).to_bytes(16, "little") for word in before]
    for parent in range(64, 128):
        left = 2 * parent + 1
        if hidden[parent]:
            nodes[left], nodes[left + 1] = roots.get(left, bytes(16)), roots.get(left + 1, bytes(16))
        else:
            expanded = prg(nodes[parent], iv, parent, 32)
            nodes[left], nodes[left + 1] = expanded[:16], expanded[16:]
    return [str(int.from_bytes(seed, "little")) for seed in nodes]


def write(name, pk, message, signature, corrupt_boundary=False):
    emitter, digest, iv = leaf_body(pk, message, signature)
    common = source(emitter).encode()
    if common != (ROOT / "guest/bavc-recursive.py").read_bytes():
        raise AssertionError("test vector changed the common bytecode source")
    states = native_states(signature, iv)
    before = states[1]
    changed_parent = None
    if corrupt_boundary:
        _, _, hidden = openings(signature)
        changed_parent = next(parent for parent in range(64, 128) if not hidden[parent])
        before = [str(int(value) ^ 1) if index == changed_parent else value for index, value in enumerate(before)]
    after = advance(signature, iv, before)
    witness = {**emitter.witness, "state_in": [before], "suffix_count": [[str(gpow(4607 - 257))]]}
    document = {"index": 1, "binding": [str(int.from_bytes(digest[i:i+16], "little")) for i in (0, 16)],
                "expected_after": after, "witness": witness}
    (ROOT / f"inputs/{name}.json").write_text(json.dumps(document) + "\n")
    return {"name": name, "source_sha256": hashlib.sha256(common).hexdigest(),
            "binding_hex": digest.hex(), "changed_state_parent": changed_parent,
            "scope": "valid partial transition; combined root must reject"}


def main():
    pk, msg, sig = [(ROOT / f"inputs/kat.{part}.bin").read_bytes() for part in ("pk", "message", "sig")]
    changed_message = bytes([msg[0] ^ 1]) + msg[1:]
    results = [write("bavc-tile-mixed-message-1", pk, changed_message, sig),
               write("bavc-tile-boundary-1", pk, msg, sig, True)]
    for part, data in (("pk", pk), ("message", changed_message), ("sig", sig)):
        (ROOT / f"inputs/tile-mixed-message.{part}.bin").write_bytes(data)
    (ROOT / "out/tile-negative-vectors.json").write_text(json.dumps(results, indent=2) + "\n")
    print(json.dumps(results))


if __name__ == "__main__":
    main()
