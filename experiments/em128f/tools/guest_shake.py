"""Emit SHAKE128 using leanVM's raw Keccak permutation, without an ISA change.

Only lengths and domains specialize bytecode. All message/transcript bytes are
untrusted witnesses, constrained before use. Output advice is checked in full.
"""
import hashlib
import json
import pathlib
import importlib.util
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[1]
CELL_SIZES = (16,) * 8 + (8,) + (16,) * 4
PRELUDE = """from snark_lib import *

@inline
def pin_byte(value):
    bits = StackBuf(8)
    hint_decompose_bits(bits, value, 8)
    rebuilt = 0
    for i in unroll(0, 8):
        bits[i] = bits[i] * bits[i]
        rebuilt += bits[i] * const(2 ** i)
    assert rebuilt == value
    return

"""


def pack(values):
    terms = [f"({v}) * {1 << (8 * i)}" if i else str(v)
             for i, v in enumerate(values) if str(v) != "0"]
    return " + ".join(terms) or "0"


def cells(values):
    if len(values) != 200:
        raise ValueError("expected 200 state bytes")
    offset = 0
    output = []
    for size in CELL_SIZES:
        output.append(pack(values[offset:offset + size]))
        offset += size
    return output


class Emitter:
    def __init__(self, compact=False):
        self.lines = [PRELUDE, "def main():"]
        self.witness = {}
        self.serial = 0
        self.compact = compact

    def line(self, value):
        self.lines.append("    " + value)

    def bytes(self, name, values):
        if not values:
            return []
        self.line(f"{name} = StackBuf({len(values)})")
        self.line(f'hint_witness({name}, "{name}")')
        self.line(f"for i in unroll(0, {len(values)}):")
        self.lines.append(f"        pin_byte({name}[i])")
        self.witness[name] = [[str(v) for v in values]]
        return [f"{name}[{i}]" for i in range(len(values))]

    def permutation(self, inputs, previous=None):
        name = f"state_{self.serial}"
        self.serial += 1
        expressions = [value if previous is None else f"{previous}[{i}] + ({value})"
                       for i, value in enumerate(cells(inputs))]
        if self.compact:
            self.line(f"{name}_in = [{', '.join(expressions)}]")
        else:
            self.line(f"{name}_in = StackBuf(13)")
            for i, expression in enumerate(expressions):
                self.line(f"{name}_in[{i}] = {expression}")
        self.line(f"{name} = StackBuf(13)")
        rate = ", ".join(f"{name}_in[{i}]" for i in range(9))
        self.line(f"keccak_row([{rate}], {name}, cap={name}_in[9:13], out_all=1)")
        return name

    def bind_output(self, state, output, offset, count):
        consumed = 0
        for cell, width in enumerate(CELL_SIZES):
            if consumed >= count:
                break
            size = min(width, count - consumed)
            if size != width:
                # Bind the whole cell; its trailing bytes are advice too.
                raise ValueError("output binding must end at a state-cell boundary")
            expected = pack(output[offset + consumed:offset + consumed + size])
            self.line(f"assert {state}[{cell}] == {expected}")
            consumed += size

    def shake(self, refs, data, length, label):
        if len(refs) != len(data):
            raise ValueError("input shape mismatch")
        padded = refs + ["31"]
        padded += ["0"] * ((-len(padded)) % 168)
        padded[-1] = f"({padded[-1]} + 128)"
        state = None
        for start in range(0, len(padded), 168):
            state = self.permutation(padded[start:start + 168] + ["0"] * 32, state)
        # Extra advice bytes finish the last output cell; every byte is checked.
        rounded = length
        while rounded % 168 not in (0, 16, 32, 48, 64, 80, 96, 112, 128, 136, 152):
            rounded += 1
        value = hashlib.shake_128(data).digest(rounded)
        output = self.bytes(label, value)
        for start in range(0, rounded, 168):
            if start:
                state = self.permutation(["0"] * 200, state)
            self.bind_output(state, output, start, min(168, rounded - start))
        return output[:length], value[:length]

    def publish(self, refs):
        if len(refs) != 32:
            raise ValueError("public output must be 32 bytes")
        self.line("public = GEN ** 0")
        self.line(f"public[1] = {pack(refs[:16])}")
        self.line(f"public[GEN] = {pack(refs[16:])}")
        self.line("return")

    def save(self, name, public_bytes):
        source = "\n".join(self.lines) + "\n"
        (ROOT / f"guest/{name}.py").write_text(source)
        pi = [str(int.from_bytes(public_bytes[i:i + 16], "little")) for i in (0, 16)]
        document = {"public_input": pi, "witness": self.witness}
        (ROOT / f"inputs/{name}.json").write_text(json.dumps(document) + "\n")
        return document


def prefix(vector):
    started = time.monotonic_ns()
    pk, msg, sig = [(ROOT / f"inputs/{vector}.{part}.bin").read_bytes()
                    for part in ("pk", "message", "sig")]
    if len(pk) != 32 or len(sig) != 4170:
        raise ValueError("invalid EM-128f serialized length")
    emitter = Emitter()
    public_key = emitter.bytes("pk", pk)
    message = emitter.bytes("message", msg)
    signature = emitter.bytes("signature", sig)
    mu, mu_value = emitter.shake(public_key + message + ["8"], pk + msg + b"\x08", 32, "mu")
    iv_pre = signature[4150:4166]
    iv, iv_value = emitter.shake(iv_pre + mu + ["4"], sig[4150:4166] + mu_value + b"\x04", 16, "iv")
    tag = b"FAEST-EM-128f-v3:prefix-only\x00" + len(msg).to_bytes(8, "little")
    refs = [str(v) for v in tag] + public_key + message + signature + mu + iv
    data = tag + pk + msg + sig + mu_value + iv_value
    commitment, digest = emitter.shake(refs, data, 32, "commitment")
    emitter.publish(commitment)
    document = emitter.save(f"prefix-{vector}", digest)
    result = {"scope": "transcript-prefix-only", "vector": vector,
              "mu": mu_value.hex(), "iv": iv_value.hex(), "public_commitment": digest.hex(),
              "preparation_ns": time.monotonic_ns() - started,
              "permutations": emitter.serial, "witness_entries": len(document["witness"])}
    (ROOT / f"out/prefix-{vector}.json").write_text(json.dumps(result, indent=2) + "\n")


def shake_test(length, output_length):
    data = bytes((i * 73 + 19) % 256 for i in range(length))
    emitter = Emitter()
    refs = emitter.bytes("message", data)
    output, value = emitter.shake(refs, data, output_length, "digest")
    commitment, digest = emitter.shake(output, value, 32, "commitment")
    emitter.publish(commitment)
    emitter.save(f"shake-{length}-{output_length}", digest)


def all_lanes_test():
    source = ROOT / "tools/reference/keccak.py"
    spec = importlib.util.spec_from_file_location("reference_keccak", source)
    module = importlib.util.module_from_spec(spec)
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous
    data = bytes((i * 37 + 91) % 256 for i in range(200))
    lanes = [int.from_bytes(data[i:i + 8], "little") for i in range(0, 200, 8)]
    matrix = [[lanes[x + 5 * y] for y in range(5)] for x in range(5)]
    module._keccak_f(matrix)
    expected = b"".join(matrix[i % 5][i // 5].to_bytes(8, "little") for i in range(25))
    emitter = Emitter()
    inputs = emitter.bytes("state_input", data)
    state = emitter.permutation(inputs)
    outputs = emitter.bytes("state_output", expected)
    emitter.bind_output(state, outputs, 0, 200)
    emitter.publish(outputs[:32])
    emitter.save("keccak-all-lanes", expected[:32])


if __name__ == "__main__":
    for name in ("kat", "independent"):
        prefix(name)
    for length in (0, 1, 166, 167, 168, 169, 335, 336):
        shake_test(length, 337)
    all_lanes_test()
