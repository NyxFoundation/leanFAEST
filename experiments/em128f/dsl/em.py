def byte_conjugates(bits: StackBuf(8)):
    output = StackBuf(8)
    for power in unroll(0, 8):
        value = 0
        for bit in unroll(0, 8):
            value += bits[bit] * BYTE_ALPHA[bit]
        output[power] = value
        bits = [bits[0] + bits[4] + bits[6], bits[4] + bits[6] + bits[7], bits[1] + bits[5], bits[4] + bits[6] + bits[7] + bits[5], bits[2] + bits[4] + bits[7], bits[5] + bits[6], bits[3] + bits[5], bits[6] + bits[7]]
    return output


def forward_sbox(bits, delta7):
    input = StackBuf(8)
    for bit in unroll(0, 8):
        input[bit] = bits[GEN ** bit]
    x = byte_conjugates(input)
    p1 = StackBuf(4)
    f1 = StackBuf(4)
    for i in unroll(0, 4):
        p1[i] = x[2 * i] * x[2 * i + 1]
        f1[i] = SBOX_ZETA[2 * i] * x[2 * i + 1] + SBOX_ZETA[2 * i + 1] * x[2 * i]
    p2 = StackBuf(2)
    f2 = StackBuf(2)
    for i in unroll(0, 2):
        p2[i] = p1[2 * i] * p1[2 * i + 1]
        f2[i] = f1[2 * i] * p1[2 * i + 1] + f1[2 * i + 1] * p1[2 * i]
    return f2[0] * p2[1] + f2[1] * p2[0] + SBOX_ZETA[8] * delta7


def inverse_sbox(bits, delta):
    affine = StackBuf(8)
    for i in unroll(0, 8):
        value = bits[GEN ** ((i + 7) % 8)] + bits[GEN ** ((i + 5) % 8)] + bits[GEN ** ((i + 2) % 8)]
        if const(i == 0):
            value += delta
        if const(i == 2):
            value += delta
        affine[i] = value
    x = byte_conjugates(affine)
    result = x[1]
    for i in unroll(2, 8):
        result *= x[i]
    return result


def em_round_keys(tabs, pk, delta):
    key = StackBuf(4)
    for word in unroll(0, 4):
        packed = 0
        for byte in unroll(0, 4):
            packed += pk[GEN ** (4 * word + byte)] * const(2 ** (8 * byte))
        key[word] = packed
    words = key_schedule(key, tabs)
    output = HeapBuf(1408)
    for word in unroll(0, 44):
        bits = StackBuf(32)
        hint_decompose_bits(bits, words[word], 32)
        packed = 0
        for bit in unroll(0, 32):
            bits[bit] = bits[bit] * bits[bit]
            packed += bits[bit] * const(2 ** bit)
            output[GEN ** (word * 32 + bit)] = bits[bit] * delta
        assert packed == words[word]
    return output


def em_forward(state, rk, powers: StackBuf(7), round: Const):
    sbox = HeapBuf(16)
    output = HeapBuf(16)
    for byte in unroll(0, 16):
        sbox[GEN ** byte] = forward_sbox(state * GEN ** (8 * byte), powers[6])
    for col in unroll(0, 4):
        shifted = StackBuf(4)
        for row in unroll(0, 4):
            shifted[row] = sbox[GEN ** (4 * ((col + row) % 4) + row)]
        total = shifted[0] + shifted[1] + shifted[2] + shifted[3]
        for row in unroll(0, 4):
            mixed = shifted[row] + total + BYTE_ALPHA[1] * (shifted[row] + shifted[(row + 1) % 4])
            key = 0
            for bit in unroll(0, 8):
                key += rk[GEN ** ((2 * round + 1) * 128 + (col * 4 + row) * 8 + bit)] * BYTE_ALPHA[bit]
            output[GEN ** (col * 4 + row)] = mixed + key * powers[5]
    return output


def em_next_state(st, rk, round: Const):
    doubled = HeapBuf(128)
    output = HeapBuf(128)
    for byte in unroll(0, 16):
        a = StackBuf(8)
        for bit in unroll(0, 8):
            a[bit] = st[GEN ** (8 * byte + bit)]
        b = [a[7], a[0] + a[7], a[1], a[2] + a[7], a[3] + a[7], a[4], a[5], a[6]]
        for bit in unroll(0, 8):
            doubled[GEN ** (8 * byte + bit)] = b[bit]
    for col in unroll(0, 4):
        for bit in unroll(0, 8):
            total = 0
            for row in unroll(0, 4):
                total += st[GEN ** (32 * col + 8 * row + bit)]
            for row in unroll(0, 4):
                position = const(32 * col + 8 * row + bit)
                output[GEN ** position] = st[GEN ** position] + total + doubled[GEN ** position] + doubled[GEN ** (32 * col + 8 * ((row + 1) % 4) + bit)] + rk[GEN ** ((2 * round + 2) * 128 + position)]
    return output


def em_round(w, state, rk, output, powers: StackBuf(7), h0, h1, sd: StackBuf(4), round: Const):
    st = HeapBuf(128)
    if const(round == 4):
        for bit in unroll(0, 128):
            st[GEN ** bit] = output[GEN ** bit] + rk[GEN ** (1280 + bit)]
    else:
        for bit in unroll(0, 128):
            st[GEN ** bit] = w[GEN ** (128 * (round + 1) + bit)]
    forward = em_forward(state, rk, powers, round)
    for col in unroll(0, 4):
        for row in unroll(0, 4):
            reverse = inverse_sbox(st * GEN ** (8 * (4 * ((col + 4 - row) % 4) + row)), powers[0])
            value = reverse + forward[GEN ** (4 * col + row)]
            h0 = h0 * sd[2] + value
            h1 = h1 * sd[3] + value
    if const(round != 4):
        next_state = em_next_state(st, rk, round)
    else:
        next_state = st
    return next_state, h0, h1


def em_witness(q, signature, delta):
    w = HeapBuf(640)
    for byte in unroll(0, 80):
        bits = unpack_bits(signature[GEN ** (1734 + byte)])
        for bit in unroll(0, 8):
            w[GEN ** (8 * byte + bit)] = q[GEN ** (8 * byte + bit)] + bits[bit] * delta
    return w


def em_verify(q, signature, pk, delta, challenge, tabs):
    powers = StackBuf(7)
    powers[0] = delta
    for i in unroll(1, 7):
        powers[i] = powers[i - 1] * delta
    sd = StackBuf(4)
    for i in unroll(0, 3):
        sd[i] = field_from_bytes(challenge * GEN ** (16 * i), 16)
    sd[3] = field_from_bytes(challenge * GEN ** 48, 8)
    state = HeapBuf(128)
    output = HeapBuf(128)
    w = em_witness(q, signature, delta)
    rk = em_round_keys(tabs, pk, delta)
    for byte in unroll(0, 16):
        bits = unpack_bits(pk[GEN ** (16 + byte)])
        for bit in unroll(0, 8):
            output[GEN ** (8 * byte + bit)] = w[GEN ** (8 * byte + bit)] + bits[bit] * delta
            state[GEN ** (8 * byte + bit)] = w[GEN ** (8 * byte + bit)] + rk[GEN ** (8 * byte + bit)]
    h0 = 0
    h1 = 0
    for bit in unroll(0, 640):
        value = w[GEN ** bit] * (w[GEN ** bit] + delta) * powers[4]
        h0 = h0 * sd[2] + value
        h1 = h1 * sd[3] + value
    value = w[1] * w[GEN] * powers[4]
    h0 = h0 * sd[2] + value
    h1 = h1 * sd[3] + value
    for round in unroll(0, 5):
        state, h0, h1 = em_round(w, state, rk, output, powers, h0, h1, sd, round)
    qstar = q[GEN ** 640]
    for i in unroll(1, 6):
        qstar += q[GEN ** (640 + i)] * powers[i - 1]
    result = h0 * sd[0] + h1 * sd[1] + qstar
    for i in unroll(0, 6):
        coefficient = field_from_bytes(signature * GEN ** (1814 + 16 * i), 16)
        result += coefficient * powers[i]
    return result
