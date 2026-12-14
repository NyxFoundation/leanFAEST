"""Translate the pinned FAEST public linear maps to guest constants."""
from vole_reference import tables


def transpose(rows, width):
    return [sum(((row >> bit) & 1) << j for j, row in enumerate(rows))
            for bit in range(width)]


def constants():
    table = tables()
    crt = transpose(table["W_CRT"], 120)
    tree = transpose(table["W_TREE"], 120)
    gate = transpose(table["W_GATE"], 312)
    reduced, start = [], 0
    for instance, modulus in enumerate(table["TREE_MODULI"]):
        degree = 8 if instance == 0 else 7
        for power in range(15):
            value = 1 << power
            for high in range(power, degree - 1, -1):
                if (value >> high) & 1:
                    value ^= modulus << (high - degree)
            mapped = 0
            for bit in range(degree):
                if (value >> bit) & 1:
                    mapped ^= tree[start + bit]
            reduced.append(mapped)
        start += degree
    arrays = {"CRT_COLUMNS": crt, "TREE_REDUCED": reduced,
              "GATE_COLUMNS": gate, "G_COEFFICIENTS": table["G"]}
    return "\n".join(f"{name} = {value}" for name, value in arrays.items()) + "\n"
