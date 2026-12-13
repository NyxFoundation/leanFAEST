# public_input: 0, 0
from snark_lib import *

W = 305419896

@inline
def pintab(wtab, ws, at: Const, w):
    hint_windows_exponent(ws, w, 0, 8, 4, at)
    assert log(ws[at]) < 256
    assert log(ws[at + 1]) < 256
    assert log(ws[at + 2]) < 256
    assert log(ws[at + 3]) < 256
    rebuilt = wtab[ws[at]] + wtab[ws[at + 1]] * const(256) + wtab[ws[at + 2]] * const(65536) + wtab[ws[at + 3]] * const(16777216)
    assert w == rebuilt
    return


def twice(tabs, wtab, v: Const):
    ws = StackBuf(16)
    pintab(wtab, ws, 0, v)
    pintab(wtab, ws, 4, v * const(16777216))
    return


def main():
    tabs = HeapBuf(2560)
    tabs[GEN ** 27] = 1173008303
    wt = HeapBuf(256)
    for n in unroll(0, 256):
        wt[GEN ** n] = const(n)
    wtab = wt
    a = StackBuf(1)
    a[0] = W
    twice(wtab, wtab, 4)
    return
