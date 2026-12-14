"""Independent VOLE reconstruction, differential against the pinned C traces."""
import hashlib
import json
import re
from reference_check import ROOT, openings, pos_in_tree, prg, shake


def tables():
    path = ROOT / "build/ref/tables_128f.h"
    text = path.read_text()
    result = {}
    for name in ("W_CRT", "W_TREE", "W_GATE", "G", "TREE_MODULI"):
        body = text.split(f"FAEST_128F_{name}[", 1)[1].split("=", 1)[1].split(";", 1)[0]
        if name == "TREE_MODULI":
            result[name] = [int(v, 16) for v in re.findall(r"UINT16_C\((0x[0-9a-f]+)\)", body)]
        else:
            rows = re.findall(r"\{([^{}]+)\}", body)
            result[name] = [sum(int(v, 16) << (64 * i) for i, v in enumerate(
                re.findall(r"UINT64_C\((0x[0-9a-f]+)\)", row))) for row in rows]
    result["source_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    return result


def raw_columns(signature, iv):
    indices, nodes, _ = openings(signature)
    for parent in range(2303):
        if parent in nodes:
            output = prg(nodes[parent], iv, parent, 32)
            nodes[2 * parent + 1], nodes[2 * parent + 2] = output[:16], output[16:]
    columns = []
    for instance, missing in enumerate(indices):
        depth = 8 if instance == 0 else 7
        accum = [0] * depth
        for leaf in range(1 << depth):
            if leaf == missing:
                continue
            seed = nodes[pos_in_tree(instance, leaf)]
            output = int.from_bytes(prg(seed, iv, instance ^ 0x80000000, 90), "little")
            for bit in range(depth):
                if ((leaf ^ missing) >> bit) & 1:
                    accum[bit] ^= output
        if instance:
            correction = int.from_bytes(signature[(instance - 1) * 80:instance * 80], "little")
            accum = [v ^ (correction if (missing >> bit) & 1 else 0)
                     for bit, v in enumerate(accum)]
        columns.extend(accum)
    return columns


def matrix(rows, value):
    return sum(((row & value).bit_count() & 1) << i for i, row in enumerate(rows))


def masks(columns, table):
    result = []
    for mask in range(10):
        at, combined = 0, 0
        for instance, modulus in enumerate(table["TREE_MODULI"]):
            depth = 8 if instance == 0 else 7
            value = 0
            for degree in range(depth):
                for bit in range(depth):
                    value ^= ((columns[at + bit] >> (640 + 8 * mask + degree)) & 1) << (degree + bit)
            for high in range(2 * depth - 2, depth - 1, -1):
                if (value >> high) & 1:
                    value ^= modulus << (high - depth)
            combined |= value << at
            at += depth
        result.append(combined)
    return result


def reconstruct(signature, iv):
    table = tables()
    raw = raw_columns(signature, iv)
    challenge = int.from_bytes(signature[4134:4150], "little")
    delta = matrix(table["W_CRT"], challenge)
    # Q_dest only receives its first 120 columns; the remaining eight are zero.
    assert all(value == 0 for value in table["W_CRT"][120:])
    q = [matrix(table["W_CRT"], sum(((v >> bit) & 1) << j
                                    for j, v in enumerate(raw))) for bit in range(640)]
    gates = [0] * 10
    for gate, coefficients in enumerate(table["G"]):
        value = 0
        for bit, column in enumerate(raw):
            if (coefficients >> bit) & 1:
                value ^= column & ((1 << 128) - 1)
        h = int.from_bytes(shake(iv + gate.to_bytes(4, "little") + value.to_bytes(16, "little"), 5, 2), "little")
        gamma = (coefficients & challenge).bit_count() & 1
        for mask in range(10):
            c = (signature[1280 + mask * 39 + gate // 8] >> (gate % 8)) & 1
            gates[mask] |= (((h >> mask) & 1) ^ (gamma & c)) << gate
    r = masks(raw, table)
    qbar = [matrix(table["W_TREE"], r[m]) ^ matrix(table["W_GATE"], gates[m])
            for m in range(10)]
    return {"raw": raw, "Delta": delta.to_bytes(16, "little"),
            "q_bar": b"".join(v.to_bytes(16, "little") for v in qbar),
            "Q_row": b"".join(v.to_bytes(16, "little") for v in q + qbar)}


def main():
    result = {"scope": "native differential only", "tables": tables()["source_sha256"]}
    for vector in ("kat", "independent"):
        sig = (ROOT / f"inputs/{vector}.sig.bin").read_bytes()
        directory = ROOT / f"out/trace-{vector}"
        output = reconstruct(sig, (directory / "iv.bin").read_bytes())
        for name in ("Delta", "q_bar", "Q_row"):
            assert output[name] == (directory / f"{name}.bin").read_bytes(), (vector, name)
        raw = b"".join(v.to_bytes(90, "little") for v in output["raw"])
        (ROOT / f"out/vole-raw-{vector}.bin").write_bytes(raw)
        result[vector] = {"matched": ["Delta", "q_bar", "Q_row"], "raw_bytes": len(raw),
                          "raw_sha256": hashlib.sha256(raw).hexdigest()}
    (ROOT / "out/vole-reference.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
