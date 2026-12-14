"""Build a general verifier from public signature bytes, including final acceptance."""
import hashlib
import json
import time
from bavc_guest import ROOT, Emitter, helper_source, emit_bavc, pack, bavc
from field_reference import guest_constants, words
from em_reference import vole_hash, em
from vole_guest import emit_raw
from vole_reference import reconstruct
from vole_tables import constants


def source(inline_prg=False, prepared_prg=False, checked_key=False, balanced_bounds=False, fixed_tables=False):
    helpers = constants() + guest_constants() + helper_source()
    for part in ("vole", "vole_linear", "field", "em"):
        helpers += "\n" + (ROOT / f"dsl/{part}.py").read_text()
    if inline_prg:
        for function in ("add32", "aes_block", "prg_blocks"):
            helpers = helpers.replace(f"def {function}(", f"@inline\ndef {function}(")
    if prepared_prg:
        from prepare_prg_guest import transform
        helpers = transform(helpers, checked_key, balanced_bounds, fixed_tables)
    return helpers


def reconstruction(emitter, pk, msg, sig):
    pr, mr, sr = [emitter.bytes(name, value) for name, value in
                  (("pk", pk), ("message", msg), ("signature", sig))]
    mu, mv = emitter.shake(pr + mr + ["8"], pk + msg + b"\x08", 32, "mu")
    iv, ivv = emitter.shake(sr[4150:4166] + mu + ["4"], sig[4150:4166] + mv + b"\x04", 16, "iv")
    emit_bavc(emitter, sr, iv)
    hv, _ = bavc(sig, ivv)
    hr = emitter.bytes("hcom", hv)
    for lane in range(4):
        emitter.line(f"assert bavc_result[{lane}] == {pack(hr[8 * lane:8 * lane + 8])}")
    reconstructed = reconstruct(sig, ivv)
    qraw = b"".join(v.to_bytes(90, "little") for v in reconstructed["raw"])
    emit_raw(emitter, iv, qraw)
    emitter.line("q, delta = vole_linear(raw, raw_advice, sig_ptr, aes_iv, challenge_bits)")
    emitter.line("q_field = mapped_matrix(q)")
    emitter.line("delta_field = field_encode(delta)")
    return pr, mr, sr, mu, mv, hr, hv, reconstructed


def consistency(emitter, sig, sr, mu, mv, hr, hv, reconstructed):
    refs = mu + hr + sr[:1670] + sr[4150:4166] + ["9"]
    data = mv + hv + sig[:1670] + sig[4150:4166] + b"\x09"
    c1, c1v = emitter.shake(refs, data, 136, "chall_1")
    emitter.line("c1_ptr = addr(chall_1)")
    emitter.line("v_field = vole_consistency(q_field, delta_field, c1_ptr, sig_ptr * GEN ** 1670)")
    q = words(reconstructed["Q_row"])
    delta = words(reconstructed["Delta"])[0]
    vv = vole_hash(q, c1v, delta, sig[1670:1734])
    vr = emitter.bytes("v_tilde", vv)
    emitter.line("v_ptr = addr(v_tilde)")
    emitter.line("for field in unroll(0, 4):")
    emitter.line("    expected = field_from_bytes(v_ptr * GEN ** (16 * field), 16)")
    emitter.line("    assert v_field[field] == expected")
    refs = c1 + sr[1670:1734] + vr + sr[1734:1814] + ["10"]
    data = c1v + sig[1670:1734] + vv + sig[1734:1814] + b"\x0a"
    c2, c2v = emitter.shake(refs, data, 56, "chall_2")
    return q, delta, c2, c2v


def acceptance(emitter, pk, sig, sr, q, delta, c2, c2v):
    emitter.line("pk_ptr = addr(pk)")
    emitter.line("c2_ptr = addr(chall_2)")
    emitter.line("a0_field = em_verify(q_field, sig_ptr, pk_ptr, delta_field, c2_ptr, tabs)")
    a0v = em(q, sig, pk, delta, c2v)
    a0 = emitter.bytes("a0_tilde", a0v)
    emitter.line("a0_ptr = addr(a0_tilde)")
    emitter.line("a0_expected = field_from_bytes(a0_ptr, 16)")
    emitter.line("assert a0_field == a0_expected")
    refs = c2 + a0 + sr[1814:1910] + sr[4166:4170] + ["11"]
    data = c2v + a0v + sig[1814:1910] + sig[4166:4170] + b"\x0b"
    c3, _ = emitter.shake(refs, data, 16, "chall_3_computed")
    emitter.line("for byte in unroll(0, 16):")
    emitter.line("    assert chall_3_computed[byte] == signature[4134 + byte]")


def build(vector, name=None, mutate=None, inline_prg=False, prepared_prg=False, checked_key=False, balanced_bounds=False, fixed_tables=False):
    started = time.monotonic_ns()
    pk, msg, sig = [(ROOT / f"inputs/{vector}.{part}.bin").read_bytes()
                    for part in ("pk", "message", "sig")]
    if mutate:
        pk, msg, sig = mutate(pk, msg, sig)
    emitter = Emitter(compact=True)
    emitter.lines[0] = "from snark_lib import *\n" + source(inline_prg, prepared_prg, checked_key, balanced_bounds, fixed_tables) + emitter.lines[0].replace("from snark_lib import *", "")
    pr, mr, sr, mu, mv, hr, hv, reconstructed = reconstruction(emitter, pk, msg, sig)
    q, delta, c2, c2v = consistency(emitter, sig, sr, mu, mv, hr, hv, reconstructed)
    acceptance(emitter, pk, sig, sr, q, delta, c2, c2v)
    tag = b"FAEST-EM-128f-v3:verification\0" + len(msg).to_bytes(8, "little")
    refs, data = list(map(str, tag)) + pr + mr + sr, tag + pk + msg + sig
    commitment, digest = emitter.shake(refs, data, 32, "commitment")
    emitter.publish(commitment)
    if prepared_prg:
        from prepare_prg_guest import main_lines
        emitter.lines = main_lines(emitter.lines)
    if fixed_tables:
        from prepare_prg_guest import fixed_table_main
        emitter.lines = fixed_table_main(emitter.lines)
    name = name or f"full-paired-{vector}"
    emitter.save(name, digest)
    metadata = {"scope": "full-FAEST-verifier-candidate", "preparation_ns": time.monotonic_ns() - started,
                "source_sha256": hashlib.sha256((ROOT / f"guest/{name}.py").read_bytes()).hexdigest(),
                "signature_sha256": hashlib.sha256(sig).hexdigest(), "pk_sha256": hashlib.sha256(pk).hexdigest(),
                "message_sha256": hashlib.sha256(msg).hexdigest(),
                "configuration": {"inline_prg": inline_prg, "prepared_prg": prepared_prg,
                                  "checked_key": checked_key, "balanced_bounds": balanced_bounds,
                                  "fixed_tables": fixed_tables}}
    (ROOT / f"out/{name}.json").write_text(json.dumps(metadata, indent=2) + "\n")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--variant", choices=("paired", "inline", "prepared", "prepared-key", "balanced", "fixed"), default="paired")
    variant = parser.parse_args().variant
    for vector in ("kat", "independent"):
        build(vector, f"full-{variant}-{vector}", inline_prg=variant == "inline",
              prepared_prg=variant in ("prepared", "prepared-key", "balanced", "fixed"),
              checked_key=variant in ("prepared-key", "balanced", "fixed"),
              balanced_bounds=variant in ("balanced", "fixed"), fixed_tables=variant == "fixed")
