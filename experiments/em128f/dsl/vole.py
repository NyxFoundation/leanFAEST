# Inputs are reconstructed BAVC seeds and the actual signature challenge.
def vole_leaf(tabs, nodes, hidden, iv: StackBuf(4), delta: StackBuf(8), leaf_bits: StackBuf(8), node, key_at, tweak, previous):
    key = [nodes[key_at], nodes[key_at * GEN], nodes[key_at * GEN ** 2], nodes[key_at * GEN ** 3]]
    expanded = prg_blocks(tabs, key, iv, tweak, 6)
    present = 1 + hidden[node]
    result = HeapBuf(192)
    for bit in unroll(0, 8):
        select = present * (delta[bit] + leaf_bits[bit])
        for word in unroll(0, 24):
            result[GEN ** (bit * 24 + word)] = previous[GEN ** (bit * 24 + word)] + select * expanded[word]
    return result


def vole_instance(tabs, nodes, hidden, iv: StackBuf(4), challenge_bits: StackBuf(128), signature, raw, instance: Const, depth: Const, start: Const):
    delta = StackBuf(8)
    for bit in unroll(0, depth):
        delta[bit] = challenge_bits[start + bit]
    for bit in unroll(depth, 8):
        delta[bit] = 0
    accum = HeapBuf(192)
    for word in unroll(0, 192):
        accum[GEN ** word] = 0
    for leaf in unroll(0, 2 ** depth):
        leaf_bits = StackBuf(8)
        for bit in unroll(0, 8):
            leaf_bits[bit] = const((leaf // (2 ** bit)) % 2)
        if const(leaf // 128 == 0):
            position = const(2303 + 17 * leaf + instance)
        else:
            position = const(2303 + 17 * 128 + (leaf - 128) + instance)
        accum = vole_leaf(tabs, nodes, hidden, iv, delta, leaf_bits, GEN ** position, GEN ** (4 * position), const(2147483648 + instance), accum)
    for bit in unroll(0, depth):
        for word in unroll(0, 24):
            value = accum[GEN ** (bit * 24 + word)]
            if const(instance != 0):
                if const(word // 20 == 0):
                    correction = 0
                    for byte in unroll(0, 4):
                        correction += signature[GEN ** ((instance - 1) * 80 + word * 4 + byte)] * const(2 ** (8 * byte))
                    value += delta[bit] * correction
            raw[GEN ** ((start + bit) * 24 + word)] = value
    return


def check_raw_column(raw, advice):
    for word in unroll(0, 22):
        expected = 0
        for byte in unroll(0, 4):
            expected += advice[GEN ** (4 * word + byte)] * const(2 ** (8 * byte))
        assert raw[GEN ** word] == expected
    # Only the first 90 bytes of six AES blocks belong to the FAEST PRG output.
    last = raw[GEN ** 22]
    bits = StackBuf(32)
    hint_decompose_bits(bits, last, 32)
    rebuilt = 0
    low = 0
    for bit in unroll(0, 32):
        bits[bit] = bits[bit] * bits[bit]
        rebuilt += bits[bit] * const(2 ** bit)
    for bit in unroll(0, 16):
        low += bits[bit] * const(2 ** bit)
    assert last == rebuilt
    assert low == advice[GEN ** 88] + 256 * advice[GEN ** 89]
    return
