# Coordinates change, but the FAEST polynomial field and protocol do not.
def field_encode(value):
    bits = StackBuf(128)
    hint_decompose_bits(bits, value, 128)
    packed = 0
    mapped = 0
    for bit in unroll(0, 128):
        bits[bit] = bits[bit] * bits[bit]
        packed += bits[bit] * const(2 ** bit)
        mapped += bits[bit] * FIELD_MAP[bit]
    assert value == packed
    return mapped


def field_from_bytes(data, length: Const):
    packed = 0
    for byte in unroll(0, length):
        packed += data[GEN ** byte] * const(2 ** (8 * byte))
    mapped = field_encode(packed)
    return mapped


def mapped_matrix(q):
    result = HeapBuf(650)
    for position in mul_range(1, GEN ** 650):
        result[position] = field_encode(q[position])
    return result


def horner_five(previous: StackBuf(5), points: StackBuf(5), value):
    result = StackBuf(5)
    for i in unroll(0, 5):
        result[i] = previous[i] * points[i] + value
    return result


def vole_consistency(q, delta, challenge, u):
    points = StackBuf(5)
    for i in unroll(0, 4):
        points[i] = field_from_bytes(challenge * GEN ** (64 + 16 * i), 16)
    points[4] = field_from_bytes(challenge * GEN ** 128, 8)
    first = q[1]
    state = [first, first, first, first, first]
    for row in unroll(1, 646):
        state = horner_five(state, points, q[GEN ** row])
    result = StackBuf(4)
    for i in unroll(0, 4):
        coefficient = field_from_bytes(challenge * GEN ** (16 * i), 16)
        u_field = field_from_bytes(u * GEN ** (16 * i), 16)
        result[i] = coefficient * state[0] + state[i + 1] + q[GEN ** (646 + i)] + delta * u_field
    return result
