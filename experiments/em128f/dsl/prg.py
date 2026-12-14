# AES helpers use the imported, checked tables and round implementations.
def add32(a, b):
    ab = StackBuf(32)
    bb = StackBuf(32)
    hint_decompose_bits(ab, a, 32)
    hint_decompose_bits(bb, b, 32)
    ar = 0
    br = 0
    out = 0
    carry = 0
    for j in unroll(0, 32):
        ab[j] = ab[j] * ab[j]
        bb[j] = bb[j] * bb[j]
        ar += ab[j] * const(2 ** j)
        br += bb[j] * const(2 ** j)
        out += (ab[j] + bb[j] + carry) * const(2 ** j)
        carry = ab[j] * bb[j] + carry * (ab[j] + bb[j])
    assert a == ar
    assert b == br
    return out


def aes_block(tabs, rk: StackBuf(44), p0, p1, p2, p3):
    st0 = p0 + rk[0]
    st1 = p1 + rk[1]
    st2 = p2 + rk[2]
    st3 = p3 + rk[3]
    for r in unroll(0, 9):
        nst = enc_round(tabs, rk, r, st0, st1, st2, st3)
        st0 = nst[0]
        st1 = nst[1]
        st2 = nst[2]
        st3 = nst[3]
    out = final_round(tabs, rk, st0, st1, st2, st3)
    return out


def prg_blocks(tabs, key: StackBuf(4), iv: StackBuf(4), tweak, blocks: Const):
    rk = key_schedule(key, tabs)
    upper = add32(iv[3], tweak)
    counter = iv[0]
    output = StackBuf(24)
    for block in unroll(0, blocks):
        if const(block != 0):
            counter = add32(counter, 1)
        result = aes_block(tabs, rk, counter, iv[1], iv[2], upper)
        for word in unroll(0, 4):
            output[block * 4 + word] = result[word]
    for unused in unroll(blocks * 4, 24):
        output[unused] = 0
    return output


def aes_tables():
    tabs = HeapBuf(3584)
    for b in unroll(0, 256):
        tabs[GEN ** b] = T0C[b]
        tabs[GEN ** (256 + b)] = T1C[b]
        tabs[GEN ** (512 + b)] = T2C[b]
        tabs[GEN ** (768 + b)] = T3C[b]
        tabs[GEN ** (1024 + b)] = SC[b]
        tabs[GEN ** (1280 + b)] = S0C[b]
        tabs[GEN ** (1536 + b)] = S1C[b]
        tabs[GEN ** (1792 + b)] = S2C[b]
        tabs[GEN ** (2048 + b)] = S3C[b]
        for position in unroll(0, 4):
            tabs[GEN ** (2560 + 256 * position + b)] = const(b * 2 ** (8 * position))
    return tabs
