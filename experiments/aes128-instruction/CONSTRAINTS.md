# AES relation and proof layout

## External instruction, internal rows

There is one VM opcode per block. Its 15-column row joins the existing execution,
bytecode and memory buses. It reads key and plaintext, writes ciphertext, and
requests six packing rows (two 64-bit limbs per value). The bytecode binds the
three frame offsets; the memory bus binds each value at `fp * offset` in leanVM's
exponent-address representation. Read/access counters use the existing count
argument. No AES witness value bypasses the commitment and native verifier.

Each packing row has 71 columns: `(pc, fp, bytecode_count)`, three mutually
exclusive role flags, one Boolean half selector, and 64 Boolean raw bits.
The same bits reconstruct both the raw VM limb and eight embedded AES bytes.
This binds the key/plaintext at the start and ciphertext at the end without
assuming that a prover's byte decomposition is honest.

Ten 241-column round rows carry the call identity, ten round flags, 16 state
bytes, 16 key bytes, 16 SubBytes inputs and 180 S-box auxiliary values. Each
round has 16 state S-boxes and four key-schedule S-boxes, for 200 per block.
The first row applies the initial AddRoundKey; later rows consume the previous
round's post-AddRoundKey state. RotWord, SubWord, Rcon, XOR key expansion,
ShiftRows, MixColumns and AddRoundKey are expressed in the verifier's forms.
The tenth flag selects the final round without MixColumns.

## S-box constraints

The AES polynomial is `x^8 + x^4 + x^3 + x + 1`. Its field embeds in leanVM's
64-bit base field. `tools/derive_field.py` derives and checks the embedding and
linearized affine map; packaging tests compare all constants to the verifier.
For each S-box input `x`, the witness supplies `y, y^2, ..., y^128, z` and checks:

```
x*y + z = 1
x*z = 0
y*z = 0
(y^(2^j))^2 = y^(2^(j+1))   for j = 0..6
(y^128)^2 = y
```

For nonzero `x`, these imply `z=0`, `y=x^-1`, and `y` (therefore `x`) belongs to
the embedded 256-element field. For zero `x`, they imply `z=1`, `y=0`.
The AES affine map is a linear combination of those eight powers plus embedded
`0x63`. All identities and bus coordinates have degree at most two.

## Call separation, order and padding

Internal bus tuples include the opcode's `(pc, fp, bytecode_count)`. This ID is
derived from the existing VM/bytecode argument, not independently chosen by the
prover. Domain tags separate packing, state, key and dummy tuples from each
other and from existing VM buses. Sixteen-byte states/keys are split into two
eight-byte tuples, each with a half selector, to fit the 16-coordinate bus.

Round flags are Boolean, sum to one, and every pairwise product is zero.
The pairwise constraints are necessary in characteristic two: sum-to-one alone
allows three active flags. A row consumes round `g^r` and emits `g^(r+1)` for
exactly one `r` in 0..9. Input packing produces round zero and output packing
consumes round ten; no round flag represents a cycle. The final unused expanded
key becomes a zero terminal tuple consumed by output packing. Physical table
order is irrelevant; the bus checks logical order. Verifier layout validation
also requires exactly 10 round rows and 6 packing rows per opcode row.

All table padding rows satisfy the local constraints. Padding has no active bus
flush, through the existing row-count masks. Conditional packing transitions
emit/consume matched dummy tuples. Tests change padding witnesses and announced
row counts and require native verification to reject. Correct multi-call proofs
remain valid when physical rows are reordered; splicing identities between
different calls is rejected.

These are the intended algebraic invariants, relying on the pinned leanVM
commitment, bus and sumcheck arguments. They are not a formal soundness proof.

## Columns, rows and actual opening claims

| Table | Columns | Active rows per AES call | Local constraints |
| --- | ---: | ---: | ---: |
| XOR, MUL, SET, DEREF, JUMP, KECCAK (existing) | 13, 13, 7, 14, 14, 128 | Guest-dependent | 0, 0, 0, 0, 2, 0 |
| AES opcode | 15 | 1 | 0 (bus bindings) |
| AES round | 241 | 10 | 292 |
| AES packing | 71 | 6 | 72 |

Total table width is 516, including 56 virtual Keccak columns. The 460 remaining
table claims join four framework memory/bytecode claims, two public-input
claims, one ring-switched Keccak claim and one OOD claim: **468 actual stacked
claims**. The native verifier reports this count after constructing its opening.
It is independent of AES call count; row heights grow with calls. A single call
uses padded heights 1, 16 and 8 for the three new tables. One block does not
require the rejected approximately 4,800-column fully parallel S-box layout.

`MAX_STACKED_CLAIMS=512` and `BATCH_GRINDING_BITS=13` are unchanged. No proof-system
limit was raised. Existing derived challenges/grinding and table dimensions
follow the new relation, and the proof identifier separates it from upstream.
No claim about the combined protocol's security bits is made.

## Round-level opcode and key reuse

A separate guest round instruction could expose the state and expanded round
key, potentially reuse keys across blocks and reduce per-call witness work.
It would also need guest-visible round sequencing, extra VM memory traffic and
proofs of how expanded keys relate to the original key. Those costs have not
been measured here. Internal round rows in this implementation do not constitute
a guest round opcode.

The whole-block opcode recomputes and proves all 40 key-schedule S-boxes on every
call. Reusing a key does not currently amortize that cost. The paired-row guest
can already hoist its key schedule across blocks; this benchmark includes one
schedule and one block in each variant, so it does not measure that advantage
or predict a full-signature speedup.
