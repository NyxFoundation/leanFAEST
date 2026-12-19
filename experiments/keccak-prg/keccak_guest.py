"""Generate the Keccak-PRG variant verifier guest (NOT FAEST) and its checked witness.

Everything except the PRG is the measured em128f "fixed" guest: same SHAKE128
transcript, VOLE linear stage, QuickSilver/EM check and final chall_3 equality.
"""
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "em128f/tools"))

import full_guest  # noqa: E402
import reference_check  # noqa: E402
import vole_reference  # noqa: E402
from guest_shake import Emitter, pack  # noqa: E402
from prepare_prg_guest import fixed_table_main  # noqa: E402

TAIL = 31 * 2**32  # SHAKE128 padding byte 0x1f right after the 4 tweak bytes


def keccak_prg(key, iv, tweak, size):
    if len(key) != 16 or len(iv) != 16 or not 0 <= tweak < 2**32 or not 0 <= size <= 168:
        raise ValueError("invalid PRG arguments")
    return hashlib.shake_128(key + iv + tweak.to_bytes(4, "little")).digest(size)


def emit_bavc(emitter, signature, iv):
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
    emitter.line("roots = opening_roots_k(hidden, sig_ptr)")
    emitter.line("nodes = HeapBuf(4607)")
    emitter.line("nodes[GEN ** 0] = 0")
    emitter.line("tabs = aes_tables()")  # still used by em_verify's public-key schedule
    emitter.line(f"aes_iv = [{', '.join(pack(iv[4 * i:4 * i + 4]) for i in range(4))}]")
    emitter.line(f"iv_cell = {pack(iv)}")
    emitter.line("for parent in unroll(0, 2303):")
    emitter.line(f"    expand_node_k(nodes, roots, hidden, iv_cell, GEN ** parent, const(parent + {TAIL}))")
    emitter.line("instance_hashes = HeapBuf(68)")
    emitter.line("for instance in unroll(0, 17):")
    emitter.line("    if const(instance == 0):")
    emitter.line("        result = commitment_instance_k(nodes, hidden, sig_ptr, iv_cell, instance, 256)")
    emitter.line("    else:")
    emitter.line("        result = commitment_instance_k(nodes, hidden, sig_ptr, iv_cell, instance, 128)")
    emitter.line("    for lane in unroll(0, 4):")
    emitter.line("        instance_hashes[GEN ** (instance * 4 + lane)] = result[lane]")
    emitter.line("bavc_result = h1_lanes(instance_hashes, 68)")


def emit_raw(emitter, iv, qraw):
    emitter.line("rawc = HeapBuf(720)")
    emitter.line("vole_instance_k(nodes, hidden, iv_cell, challenge_bits, sig_ptr, rawc, 0, 8, 0)")
    emitter.line("for instance in unroll(1, 17):")
    emitter.line("    vole_instance_k(nodes, hidden, iv_cell, challenge_bits, sig_ptr, rawc, instance, 7, 8 + (instance - 1) * 7)")
    raw_refs = emitter.bytes("qraw", qraw)
    emitter.line("raw_advice = addr(qraw)")
    emitter.line("raw = HeapBuf(2880)")
    emitter.line("for column in unroll(0, 120):")
    emitter.line("    check_raw_column_k(rawc * GEN ** (column * 6), raw_advice * GEN ** (column * 90), raw * GEN ** (column * 24))")
    return raw_refs


# ponytail: the em128f generators read their PRG and emitters from module globals; swap them
# there instead of forking full_guest.py. Upgrade path: pass them as arguments.
reference_check.prg = vole_reference.prg = keccak_prg
full_guest.emit_bavc, full_guest.emit_raw = emit_bavc, emit_raw


def build(vector, name, mutate=None):
    pk, msg, sig = [(HERE / f"inputs/{vector}.{part}.bin").read_bytes()
                    for part in ("pk", "message", "sig")]
    if mutate:
        pk, msg, sig = mutate(pk, msg, sig)
    emitter = Emitter(compact=True)
    helpers = full_guest.source(prepared_prg=True, checked_key=True, balanced_bounds=True,
                                fixed_tables=True) + "\n" + (HERE / "keccak_prg.py").read_text()
    emitter.lines[0] = "from snark_lib import *\n" + helpers + emitter.lines[0].replace("from snark_lib import *", "")
    pr, mr, sr, mu, mv, hr, hv, reconstructed = full_guest.reconstruction(emitter, pk, msg, sig)
    q, delta, c2, c2v = full_guest.consistency(emitter, sig, sr, mu, mv, hr, hv, reconstructed)
    full_guest.acceptance(emitter, pk, sig, sr, q, delta, c2, c2v)
    tag = b"FAEST-EM-128f-v3-keccak-prg:verification\0" + len(msg).to_bytes(8, "little")
    refs, data = list(map(str, tag)) + pr + mr + sr, tag + pk + msg + sig
    commitment, digest = emitter.shake(refs, data, 32, "commitment")
    emitter.publish(commitment)
    emitter.lines = fixed_table_main(emitter.lines)
    emitter.save(name, digest)
    source = full_guest.ROOT / f"guest/{name}.py"
    return {"name": name, "guest": str(source), "witness": str(full_guest.ROOT / f"inputs/{name}.json"),
            "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
            "signature_sha256": hashlib.sha256(sig).hexdigest(), "binding": digest.hex()}


def flip_1814(pk, msg, sig):
    sig = bytearray(sig)
    sig[1814] ^= 1
    return pk, msg, bytes(sig)


if __name__ == "__main__":
    results = [build("keccak-a", "keccak-a"), build("keccak-b", "keccak-b"),
               build("keccak-a", "keccak-a-sig1814", flip_1814)]
    print(json.dumps(results, indent=2))
