# Keep the prepared IV, counters, output words and all callers unchanged.
@inline
def prg_blocks(tabs, key: StackBuf(4), iv, tweak, blocks: Const):
    packed_key = key[0] + key[1] * 4294967296 + key[2] * 18446744073709551616 + key[3] * 79228162514264337593543950336
    upper = iv[tweak]
    output = StackBuf(24)
    for block in unroll(0, blocks):
        plaintext = iv[GEN ** block] + iv[GEN ** 6] * 4294967296 + iv[GEN ** 7] * 18446744073709551616 + upper * 79228162514264337593543950336
        ciphertext = aes128_enc(packed_key, plaintext)
        bits = StackBuf(128)
        hint_decompose_bits(bits, ciphertext, 128)
        for bit in unroll(0, 128):
            bits[bit] = bits[bit] * bits[bit]
        rebuilt = 0
        for word in unroll(0, 4):
            packed = 0
            for bit in unroll(0, 32):
                packed += bits[32 * word + bit] * const(2 ** bit)
            output[block * 4 + word] = packed
            rebuilt += packed * const(2 ** (32 * word))
        assert rebuilt == ciphertext
    for unused in unroll(blocks * 4, 24):
        output[unused] = 0
    return output
