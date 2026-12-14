"""Constrain the real BAVC and VOLE AES reconstruction; still a partial relation."""
import hashlib
import json
import time
from bavc_guest import ROOT, Emitter, helper_source, emit_bavc, pack, bavc
from vole_reference import reconstruct
from vole_tables import constants


def emit_raw(emitter, iv, qraw):
    emitter.line("raw = HeapBuf(2880)")
    emitter.line("vole_instance(tabs, nodes, hidden, aes_iv, challenge_bits, sig_ptr, raw, 0, 8, 0)")
    emitter.line("for instance in unroll(1, 17):")
    emitter.line("    vole_instance(tabs, nodes, hidden, aes_iv, challenge_bits, sig_ptr, raw, instance, 7, 8 + (instance - 1) * 7)")
    raw_refs = emitter.bytes("qraw", qraw)
    emitter.line("raw_advice = addr(qraw)")
    emitter.line("for column in unroll(0, 120):")
    emitter.line("    check_raw_column(raw * GEN ** (column * 24), raw_advice * GEN ** (column * 90))")
    return raw_refs


def build(vector, linear=False):
    started = time.monotonic_ns()
    pk, msg, sig = [(ROOT / f"inputs/{vector}.{part}.bin").read_bytes()
                    for part in ("pk", "message", "sig")]
    emitter = Emitter(compact=True)
    helpers = helper_source() + "\n" + (ROOT / "dsl/vole.py").read_text()
    if linear:
        helpers = constants() + helpers + "\n" + (ROOT / "dsl/vole_linear.py").read_text()
    emitter.lines[0] = "from snark_lib import *\n" + helpers + emitter.lines[0].replace("from snark_lib import *", "")
    pk_refs, msg_refs, sig_refs = [emitter.bytes(name, value) for name, value in
                                  (("pk", pk), ("message", msg), ("signature", sig))]
    mu, mu_value = emitter.shake(pk_refs + msg_refs + ["8"], pk + msg + b"\x08", 32, "mu")
    iv, iv_value = emitter.shake(sig_refs[4150:4166] + mu + ["4"], sig[4150:4166] + mu_value + b"\x04", 16, "iv")
    emit_bavc(emitter, sig_refs, iv)
    hcom_value, _ = bavc(sig, iv_value)
    hcom = emitter.bytes("hcom", hcom_value)
    for lane in range(4):
        emitter.line(f"assert bavc_result[{lane}] == {pack(hcom[8 * lane:8 * lane + 8])}")
    output = reconstruct(sig, iv_value)
    qraw = b"".join(v.to_bytes(90, "little") for v in output["raw"])
    raw_refs = emit_raw(emitter, iv, qraw)
    extra, extra_refs = b"", []
    if linear:
        emitter.line("q, delta = vole_linear(raw, raw_advice, sig_ptr, aes_iv, challenge_bits)")
        q_refs = emitter.bytes("q_matrix", output["Q_row"])
        delta_refs = emitter.bytes("delta_advice", output["Delta"])
        emitter.line("q_advice = addr(q_matrix)")
        emitter.line("for row in unroll(0, 650):")
        emitter.line("    value = 0")
        emitter.line("    for byte in unroll(0, 16):")
        emitter.line("        value += q_advice[GEN ** (16 * row + byte)] * const(2 ** (8 * byte))")
        emitter.line("    assert q[GEN ** row] == value")
        emitter.line(f"assert delta == {pack(delta_refs)}")
        extra, extra_refs = output["Q_row"] + output["Delta"], q_refs + delta_refs
    scope = "vole-only" if linear else "vole-raw-only"
    tag = f"FAEST-EM-128f-v3:{scope}\0".encode() + len(msg).to_bytes(8, "little")
    data = tag + pk + msg + sig + mu_value + iv_value + hcom_value + qraw + extra
    refs = list(map(str, tag)) + pk_refs + msg_refs + sig_refs + mu + iv + hcom + raw_refs + extra_refs
    commitment, digest = emitter.shake(refs, data, 32, "commitment")
    emitter.publish(commitment)
    name = f"{'vole' if linear else 'vole-raw'}-paired-{vector}"
    emitter.save(name, digest)
    metadata = {"scope": "BAVC-and-raw-VOLE-only", "preparation_ns": time.monotonic_ns() - started,
                "source_sha256": hashlib.sha256((ROOT / f"guest/{name}.py").read_bytes()).hexdigest()}
    (ROOT / f"out/{name}.json").write_text(json.dumps(metadata, indent=2) + "\n")


if __name__ == "__main__":
    import sys
    for vector in ("kat", "independent"):
        build(vector, "--linear" in sys.argv[1:])
