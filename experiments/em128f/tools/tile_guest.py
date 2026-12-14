"""Generate two adjacent real-KAT BAVC seed-tree tiles and one common recursive guest."""
import hashlib
import json
from pathlib import Path
import re
import struct
import time

from bavc_guest import helper_source
from guest_shake import Emitter, pack
from reference_check import openings, prg, shake

ROOT = Path(__file__).resolve().parents[1]
DOMAIN = int.from_bytes(b"FAEST-BAVC-v1".ljust(16, b"\0"), "little")


def gpow(exponent):
    value = 1
    for _ in range(exponent):
        value = ((value << 1) & (2**64 - 1)) ^ (0x1b if value >> 63 else 0)
    return value


def native_states(signature, iv):
    _, roots, hidden = openings(signature)
    nodes = [bytes(16) for _ in range(4607)]
    states = [nodes.copy()]
    for parent in range(128):
        left = 2 * parent + 1
        if hidden[parent]:
            nodes[left] = roots.get(left, bytes(16))
            nodes[left + 1] = roots.get(left + 1, bytes(16))
        else:
            output = prg(nodes[parent], iv, parent, 32)
            nodes[left], nodes[left + 1] = output[:16], output[16:]
        if parent in (63, 127):
            states.append(nodes.copy())
    return [[str(int.from_bytes(seed, "little")) for seed in state] for state in states]


def differential(signature, iv, states):
    _, _, hidden = openings(signature)
    data = (ROOT / "out/trace-kat/prg.bin").read_bytes()
    trace, cursor = {}, 0
    while cursor < len(data):
        kind, tweak, size = struct.unpack_from("<III", data, cursor)
        if kind == 2 and size == 32 and tweak < 128:
            trace[tweak] = (data[cursor+12:cursor+28], data[cursor+28:cursor+44], data[cursor+44:cursor+44+size])
        cursor += 44 + size
    nodes = [int(word).to_bytes(16, "little") for word in states[-1]]
    counts = [0, 0]
    for parent in range(128):
        if hidden[parent]:
            continue
        expected = (nodes[parent], iv, nodes[2*parent+1] + nodes[2*parent+2])
        if trace.get(parent) != expected:
            raise AssertionError(f"reference seed-tree transition differs at parent {parent}")
        counts[parent // 64] += 1
    return {"reference_transition_match": True, "prg_calls_by_tile": counts,
            "aes_blocks_by_tile": [2*n for n in counts]}


def emit_openings(emitter, signature):
    emitter.line("sig_ptr = addr(signature)")
    emitter.line("challenge_bits = StackBuf(128)")
    emitter.line(f"challenge_word = {pack(signature[4134:4150])}")
    emitter.line("hint_decompose_bits(challenge_bits, challenge_word, 128)")
    emitter.line("challenge_rebuilt = 0")
    emitter.line("for bit in unroll(0, 128):")
    emitter.line("    challenge_bits[bit] = challenge_bits[bit] * challenge_bits[bit]")
    emitter.line("    challenge_rebuilt += challenge_bits[bit] * const(2 ** bit)")
    emitter.line("assert challenge_word == challenge_rebuilt")
    emitter.line("for bit in unroll(120, 128):")
    emitter.line("    assert challenge_bits[bit] == 0")
    emitter.line("hidden = HeapBuf(4607)")
    emitter.line("mark_instance(hidden, challenge_bits, 0, 8, 0)")
    emitter.line("for instance in unroll(1, 17):")
    emitter.line("    mark_instance(hidden, challenge_bits, instance, 7, 8 + (instance - 1) * 7)")
    emitter.line("roots = opening_roots(hidden, sig_ptr)")


def leaf_body(pk, message, signature):
    emitter = Emitter(compact=True)
    pr, mr, sr = [emitter.bytes(name, value) for name, value in
                  (("pk", pk), ("message", message), ("signature", signature))]
    mu, mv = emitter.shake(pr + mr + ["8"], pk + message + b"\x08", 32, "mu")
    iv, ivv = emitter.shake(sr[4150:4166] + mu + ["4"], signature[4150:4166] + mv + b"\x04", 16, "iv")
    emit_openings(emitter, sr)
    emitter.line(f"aes_iv = [{', '.join(pack(iv[4*i:4*i+4]) for i in range(4))}]")
    emitter.line("seed_tree_chunk(header, roots, hidden, aes_iv)")
    tag = b"FAEST-EM-128f-v3:verification\0" + len(message).to_bytes(8, "little")
    commitment, digest = emitter.shake(list(map(str, tag)) + pr + mr + sr,
                                      tag + pk + message + signature, 32, "commitment")
    emitter.line(f"assert header[0] == {pack(commitment[:16])}")
    emitter.line(f"assert header[1] == {pack(commitment[16:])}")
    emitter.line("return")
    emitter.lines[1] = "def faest_bavc_tile(header: StackBuf(12)):"
    return emitter, digest, ivv


def source(emitter):
    original = (ROOT / ".deps/leanvm/guests/lean_ethereum.py").read_text()
    before, tail = original.split("def main():", 1)
    _, after = tail.split("def aggregate_claims(", 1)
    recursion = before + "def aggregate_claims(" + after
    prelude, body = emitter.lines[0], "\n".join(emitter.lines[1:])
    helpers = helper_source() + (ROOT / "dsl/bavc_tile.py").read_text()
    first_function = re.search(r"^(?:@inline|def )", helpers, re.M).start()
    constants, functions = helpers[:first_function], helpers[first_function:]
    main = (ROOT / "dsl/tile_recursion.py").read_text()
    prefix = f"from snark_lib import *\nTILE_DOMAIN = {DOMAIN}\n" + constants
    return prefix + recursion.replace("from snark_lib import *", "", 1) + prelude.replace("from snark_lib import *", "") + functions + body + "\n" + main


def main():
    started = time.monotonic_ns()
    pk, message, signature = [(ROOT / f"inputs/kat.{part}.bin").read_bytes() for part in ("pk", "message", "sig")]
    emitter, binding, iv = leaf_body(pk, message, signature)
    common = source(emitter)
    (ROOT / "guest/bavc-recursive.py").write_text(common)
    states = native_states(signature, iv)
    checked = differential(signature, iv, states)
    for index in range(2):
        witness = {**emitter.witness, "state_in": [states[index]],
                   "suffix_count": [[str(gpow(4607 - (2 * (index + 1) * 64 + 1)))]]}
        document = {"index": index, "binding": [str(int.from_bytes(binding[i:i+16], "little")) for i in (0, 16)],
                    "expected_after": states[index + 1], "witness": witness}
        (ROOT / f"inputs/bavc-tile-{index}.json").write_text(json.dumps(document) + "\n")
    result = {"scope": "partial-BAVC-seed-tree-only", "ranges": [[0, 64], [64, 128]],
              "full_seed_tree_parent_count": 2303, "phase_tile_count": 36,
              "source_sha256": hashlib.sha256(common.encode()).hexdigest(),
              "preparation_ns": time.monotonic_ns() - started, "binding_hex": binding.hex(), **checked}
    (ROOT / "out/bavc-tiles-preparation.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
