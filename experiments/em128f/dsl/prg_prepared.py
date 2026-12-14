# Reuse constrained IV additions across PRG calls. No expected output is pinned.
def prepare_prg(iv: StackBuf(4)):
    prepared = HeapBuf(2345)
    counter = iv[0]
    prepared[1] = counter
    for block in unroll(1, 6):
        counter = add32(counter, 1)
        prepared[GEN ** block] = counter
    prepared[GEN ** 6] = iv[1]
    prepared[GEN ** 7] = iv[2]
    upper = iv[3]
    prepared[GEN ** 8] = upper
    for tweak in unroll(1, 2320):
        upper = add32(upper, 1)
        prepared[GEN ** (8 + tweak)] = upper
    upper = add32(iv[3], 2147483648)
    prepared[GEN ** 2328] = upper
    for instance in unroll(1, 17):
        upper = add32(upper, 1)
        prepared[GEN ** (2328 + instance)] = upper
    return prepared


@inline
def prg_blocks(tabs, key: StackBuf(4), iv, tweak, blocks: Const):
    rk = key_schedule(key, tabs)
    upper = iv[tweak]
    output = StackBuf(24)
    for block in unroll(0, blocks):
        result = aes_block(tabs, rk, iv[GEN ** block], iv[GEN ** 6], iv[GEN ** 7], upper)
        for word in unroll(0, 4):
            output[block * 4 + word] = result[word]
    for unused in unroll(blocks * 4, 24):
        output[unused] = 0
    return output
