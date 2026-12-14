"""Prepare checked advice for seed-tree end and leaf-commitment start tiles."""
import hashlib
import json
import struct
import time

from reference_check import openings, prg, shake
from tile_guest import ROOT, gpow, leaf_body, source as seed_source

NODES, WORDS = 4607, 9215
DOMAIN = int.from_bytes(b"FAEST-BAVC-v2".ljust(16, b"\0"), "little")


def source(emitter):
    text = seed_source(emitter)
    old = int.from_bytes(b"FAEST-BAVC-v1".ljust(16, b"\0"), "little")
    text = text.replace(f"TILE_DOMAIN = {old}", f"TILE_DOMAIN = {DOMAIN}")
    text = text.replace("assert header[2] == 1", "assert header[2] == 2")
    text = text.replace("assert header[3] == GEN ** 36", "assert header[3] == GEN ** 72")
    text = text.replace("assert log(header[4]) < 36", "assert log(header[4]) < 72")
    text = text.replace("assert log(header[5]) < 37", "assert log(header[5]) < 73")
    text = text.replace("seed_tree_chunk(header, roots, hidden, aes_iv)",
                        "bavc_boundary_chunk(header, roots, hidden, aes_iv, sig_ptr)")
    helpers = (ROOT / "dsl/bavc_boundary.py").read_text()
    return text.replace("def faest_bavc_tile(", helpers + "\n\ndef faest_bavc_tile(", 1)


def commitment(signature, iv, hidden, state, leaf):
    instance = leaf % 17 if leaf < 2176 else 0
    if hidden[2303 + leaf]:
        output = signature[1910 + 32*instance:1942 + 32*instance]
    else:
        output = prg(state[2303 + leaf].to_bytes(16, "little"), iv, 2303+instance, 32)
    return [int.from_bytes(output[i:i+16], "little") for i in (0, 16)]


def native_states(signature, iv):
    _, roots, hidden = openings(signature)
    state = [0] * WORDS
    snapshots, calls = {}, [0, 0, 0, 0]
    for parent in range(2303):
        if parent in (2176, 2240):
            snapshots[parent // 64] = state.copy()
        left = 2*parent + 1
        if hidden[parent]:
            values = [roots.get(left+i, bytes(16)) for i in (0, 1)]
        else:
            output = prg(state[parent].to_bytes(16, "little"), iv, parent, 32)
            values = [output[:16], output[16:]]
            if parent >= 2176:
                calls[parent//64-34] += 1
        state[left:left+2] = [int.from_bytes(value, "little") for value in values]
    snapshots[36] = state.copy()
    for leaf in range(128):
        state[NODES+2*leaf:NODES+2*leaf+2] = commitment(signature, iv, hidden, state, leaf)
        calls[2+leaf//64] += not hidden[2303+leaf]
        if leaf in (63, 127):
            snapshots[37+leaf//64] = state.copy()
    return snapshots, hidden, calls


def differential(signature, iv, snapshots, hidden):
    data = (ROOT / "out/trace-kat/prg.bin").read_bytes()
    records, cursor = set(), 0
    while cursor < len(data):
        kind, tweak, size = struct.unpack_from("<III", data, cursor)
        if kind == 2 and size == 32:
            records.add((tweak, data[cursor+12:cursor+28], data[cursor+28:cursor+44], data[cursor+44:cursor+76]))
        cursor += 44 + size
    nodes, final = snapshots[36], snapshots[38]
    checked = 0
    for parent in range(2176, 2303):
        if not hidden[parent]:
            output = b"".join(nodes[2*parent+i].to_bytes(16, "little") for i in (1, 2))
            assert (parent, nodes[parent].to_bytes(16, "little"), iv, output) in records
            checked += 1
    for leaf in range(128):
        instance = leaf % 17
        output = b"".join(final[NODES+2*leaf+i].to_bytes(16, "little") for i in (0, 1))
        if hidden[2303+leaf]:
            assert output == signature[1910+32*instance:1942+32*instance]
        else:
            assert (2303+instance, nodes[2303+leaf].to_bytes(16, "little"), iv, output) in records
            checked += 1
    return {"reference_prg_records_matched": checked, "reference_comparison_only": True}


def write_input(name, index, before, after, emitter, binding):
    phase = int(index >= 36)
    end = min((index+1)*64, 2303) if not phase else (index-35)*64
    suffix = WORDS-(2*end+1) if not phase else WORDS-(NODES+2*end)
    witness = {**emitter.witness, "state_in": [[str(value) for value in before]],
               "suffix_count": [[str(gpow(suffix))]], "phase_mode": [[str(phase)]]}
    if phase:
        witness["commitment_chunk"] = [[str(gpow(index-36))]]
    record = {"index": index, "binding": [str(int.from_bytes(binding[i:i+16], "little")) for i in (0, 16)],
              "expected_after": [str(value) for value in after], "witness": witness}
    (ROOT / f"inputs/{name}.json").write_text(json.dumps(record)+"\n")


def negative_inputs(pk, message, signature, snapshots, hidden):
    changed = bytes([message[0] ^ 1]) + message[1:]
    emitter, binding, iv = leaf_body(pk, changed, signature)
    assert source(emitter) == (ROOT / "guest/bavc-boundary-recursive.py").read_text()
    mixed, _, _ = native_states(signature, iv)
    write_input("boundary-mixed-36", 36, mixed[36], mixed[37], emitter, binding)
    emitter, binding, iv = leaf_body(pk, message, signature)
    before = snapshots[36].copy()
    changed_leaf = next(leaf for leaf in range(64) if not hidden[2303+leaf])
    before[2303+changed_leaf] ^= 1
    after = before.copy()
    for leaf in range(64):
        after[NODES+2*leaf:NODES+2*leaf+2] = commitment(signature, iv, hidden, before, leaf)
    write_input("boundary-forged-36", 36, before, after, emitter, binding)
    return {"modified_boundary_seed_position": 2303+changed_leaf,
            "mixed_message_bit": 0, "source_identical_for_mixed_input": True}


def main():
    started = time.monotonic_ns()
    pk, message, signature = [(ROOT / f"inputs/kat.{part}.bin").read_bytes() for part in ("pk", "message", "sig")]
    emitter, binding, iv = leaf_body(pk, message, signature)
    common = source(emitter)
    (ROOT / "guest/bavc-boundary-recursive.py").write_text(common)
    snapshots, hidden, calls = native_states(signature, iv)
    checked = differential(signature, iv, snapshots, hidden)
    for index in range(34, 38):
        write_input(f"boundary-{index}", index, snapshots[index], snapshots[index+1], emitter, binding)
    negatives = negative_inputs(pk, message, signature, snapshots, hidden)
    result = {"scope": "partial conditional transition; seed parents 2176..2303, commitment leaves 0..128",
              "full_signature": False, "phase_tile_count": 72, "measured_tile_indices": [34, 35, 36, 37],
              "input_state_is_not_proven_from_initial_state": True,
              "source_sha256": hashlib.sha256(common.encode()).hexdigest(), "binding_hex": binding.hex(),
              "prg_calls_by_tile": calls, "hidden_commitments_in_measured_range": sum(hidden[2303:2431]),
              "preparation_ns": time.monotonic_ns()-started, **checked, **negatives}
    (ROOT / "out/boundary-preparation.json").write_text(json.dumps(result, indent=2)+"\n")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
