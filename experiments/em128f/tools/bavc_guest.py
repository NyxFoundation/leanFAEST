"""General EM-128f BAVC guest, using native values only as checked output advice."""
import hashlib
import json
import pathlib
import re
import time
from guest_shake import Emitter, pack
from reference_check import bavc, shake

ROOT = pathlib.Path(__file__).resolve().parents[1]


def aes_source(variant="paired"):
    path = ROOT / ("dsl/aes_paired.py" if variant == "paired" else "dsl/aes_original.py")
    source = path.read_text().split("def aes_unit(", 1)[0]
    lines = [line for line in source.splitlines() if not line.startswith(
        ("#", "from snark_lib", "UNITS =", "ENC =", "OUTS_C ="))]
    # Preserve the measured generator's separator without blank lines at file EOF.
    return "\n".join(lines).rstrip("\n") + "\n\n\n"


def helper_source(variant="paired"):
    source = aes_source(variant) + (ROOT / "dsl/prg.py").read_text()
    return source + "\n" + (ROOT / "dsl/bavc.py").read_text()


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
    emitter.line("roots = opening_roots(hidden, sig_ptr)")
    emitter.line("nodes = HeapBuf(18428)")
    emitter.line("for word in unroll(0, 4):")
    emitter.line("    nodes[GEN ** word] = 0")
    emitter.line("tabs = aes_tables()")
    emitter.line(f"aes_iv = [{', '.join(pack(iv[4 * i:4 * i + 4]) for i in range(4))}]")
    emitter.line("for parent in unroll(0, 2303):")
    emitter.line("    expand_node(tabs, nodes, roots, hidden, aes_iv, GEN ** parent, GEN ** (4 * parent), const(parent))")
    emitter.line("instance_hashes = HeapBuf(68)")
    emitter.line("for instance in unroll(0, 17):")
    emitter.line("    if const(instance == 0):")
    emitter.line("        result = commitment_instance(tabs, nodes, hidden, sig_ptr, aes_iv, instance, 256)")
    emitter.line("    else:")
    emitter.line("        result = commitment_instance(tabs, nodes, hidden, sig_ptr, aes_iv, instance, 128)")
    emitter.line("    for lane in unroll(0, 4):")
    emitter.line("        instance_hashes[GEN ** (instance * 4 + lane)] = result[lane]")
    emitter.line("bavc_result = h1_lanes(instance_hashes, 68)")


def build(vector, variant="paired"):
    started = time.monotonic_ns()
    pk, msg, sig = [(ROOT / f"inputs/{vector}.{part}.bin").read_bytes()
                    for part in ("pk", "message", "sig")]
    emitter = Emitter(compact=True)
    emitter.lines[0] = "from snark_lib import *\n" + helper_source(variant) + emitter.lines[0].replace("from snark_lib import *", "")
    pk_refs = emitter.bytes("pk", pk)
    msg_refs = emitter.bytes("message", msg)
    sig_refs = emitter.bytes("signature", sig)
    mu, mu_value = emitter.shake(pk_refs + msg_refs + ["8"], pk + msg + b"\x08", 32, "mu")
    iv, iv_value = emitter.shake(sig_refs[4150:4166] + mu + ["4"], sig[4150:4166] + mu_value + b"\x04", 16, "iv")
    emit_bavc(emitter, sig_refs, iv)
    hcom_value, _ = bavc(sig, iv_value)
    hcom = emitter.bytes("hcom", hcom_value)
    for lane in range(4):
        emitter.line(f"assert bavc_result[{lane}] == {pack(hcom[8 * lane:8 * lane + 8])}")
    tag = b"FAEST-EM-128f-v3:bavc-only\x00" + len(msg).to_bytes(8, "little")
    data = tag + pk + msg + sig + mu_value + iv_value + hcom_value
    refs = list(map(str, tag)) + pk_refs + msg_refs + sig_refs + mu + iv + hcom
    commitment, digest = emitter.shake(refs, data, 32, "commitment")
    emitter.publish(commitment)
    name = f"bavc-{variant}-{vector}"
    emitter.save(name, digest)
    metadata = {"scope": "BAVC-only", "hcom": hcom_value.hex(), "preparation_ns": time.monotonic_ns() - started,
                "source_sha256": hashlib.sha256((ROOT / f"guest/{name}.py").read_bytes()).hexdigest()}
    (ROOT / f"out/{name}.json").write_text(json.dumps(metadata, indent=2) + "\n")


if __name__ == "__main__":
    for vector in ("kat", "independent"):
        build(vector)
