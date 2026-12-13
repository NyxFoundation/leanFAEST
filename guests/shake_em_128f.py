# public_input: 0, 0
# witness pk_lo: 102849527816231672682026084870643656849
# witness pk_hi: 41159564848377184547935904664025826573
# witness m0: 226794406284230326703855633814917029080
# witness m1: 141343312548875866194919416152081378346
# witness mlast: 200
# witness ipre: 76924463854218869088448143185200551258
# witness mu0: 268613136082934300092076167323217466260
# witness mu1: 328845581032303836871943863324207641542
# witness iv: 175961649464787620712689229334709549993
from snark_lib import *

def main():
    st = StackBuf(13)
    cap = StackBuf(4)
    ns = StackBuf(13)
    st2 = StackBuf(13)
    cap2 = StackBuf(4)
    ns2 = StackBuf(13)

    pk_lo = hint_witness("pk_lo")
    pk_hi = hint_witness("pk_hi")
    m0 = hint_witness("m0")
    m1 = hint_witness("m1")
    mlast = hint_witness("mlast")
    ipre = hint_witness("ipre")
    mu0 = hint_witness("mu0")
    mu1 = hint_witness("mu1")
    iv = hint_witness("iv")

    st[0] = pk_lo
    st[1] = pk_hi
    st[2] = m0
    st[3] = m1
    st[4] = mlast + const(31) * GEN ** 16
    st[5] = 0
    st[6] = 0
    st[7] = 0
    st[8] = 0
    cap[0] = 0
    cap[1] = GEN ** 63
    cap[2] = 0
    cap[3] = 0
    keccak_row([st[0], st[1], st[2], st[3], st[4], 0, 0, 0, 0], ns, cap=cap, out_all=1)

    assert ns[0] == mu0
    assert ns[1] == mu1

    st2[0] = ipre
    st2[1] = ns[0]
    st2[2] = ns[1]
    st2[3] = const(4)
    st2[4] = const(31) * GEN ** 40
    st2[5] = 0
    st2[6] = 0
    st2[7] = 0
    st2[8] = 0
    cap2[0] = 0
    cap2[1] = GEN ** 63
    cap2[2] = 0
    cap2[3] = 0
    keccak_row([st2[0], st2[1], st2[2], st2[3], st2[4], 0, 0, 0, 0], ns2, cap=cap2, out_all=1)
    assert ns2[0] == iv
    return
