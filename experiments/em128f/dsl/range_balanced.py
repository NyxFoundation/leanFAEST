# Equivalent 8-bit exponent bound, using Boolean constraints instead of DEREFs.
# Applied to 14 of the 160 byte bounds per AES block to balance table padding.
@inline
def byte_exponent_bound(value):
    bits = StackBuf(8)
    hint_decompose_bits_exponent(bits, value, 8)
    power = 1
    for bit in unroll(0, 8):
        bits[bit] = bits[bit] * bits[bit]
        power *= 1 + bits[bit] * (1 + GEN ** (2 ** bit))
    assert power == value
    return
