# leanFAEST — draft specification v0 (seed)

Status: **SKELETON. Protocol decisions are deliberately not made here; open questions have
their status recorded and resolve with the owner (marked TODO-owner).**

## Scope

- FAEST 128-bit family only: FAEST-128s, FAEST-128f, FAEST-EM-128s, FAEST-EM-128f.
- Base = faest-ref's spec **v3.0** (the repo's current submission text; note the owner's brief
  cited the v2.0 PDF — parameter pinning for this repo comes from the faest-ref build itself,
  see `docs/genesis-spike.md`).
- **Base candidate for leanFAEST: FAEST-EM-128f** (seeded): the cheapest of the four measured
  variants (29,425 AES block-equivalents per verification native; estimated ~0.17–0.24B vm
  cycles per claim) with no AES key-schedule proven (Ske = 0), which removes the most hardware
  instruction-shaped part of the port TODO if vm-side AES acceleration is ever considered.
- Everything 192/256 is out of scope (no Rijndael-192/256).

## Position in the stack

leanFAEST exists so that a lean-style zkVM consumes FAEST as a **claim type**: the same way
leanSPHINCS and leanXMSS are schemes the vm can verify in a guest and aggregate `(pubkey,
message)` claims for. leanFAEST is not affiliated with the leanEthereum or FAEST teams (see
README).

## Design frame: chunked, independently-provable leaf claims

The core, novel-looking part of the design. Measured constraints first (from the genesis spike,
not design fiction):

- A full FAEST-128s verification is of order 2.4–3.4×10⁹ vm cycles (the AES-PRG VOLE expansion
  dominates at ~98%); one leanVM leaf is budgeted ~1×10⁶ cycles. No 128-bit FAEST variant fits
  one leaf; the ratio is ~700,000× for FAEST-128s against a leanSPHINCS claim (3,735
  cycles/claim measured).
- The AES-PRG layer is the validated, bit-exact in-exec piece: the prg₄ leaf-commit (1 key
  schedule + 4 encryptions) ran at 549,990 cycles and the prg₉ VOLE-leaf expansion (1 ks + 9
  blocks) at 1,189,828 cycles for 16 instances each — i.e. ≈ 7,100 cycles per AES
  block-equivalent with the T-table + Boolean-bit-pin construction (`guests/aes_prf*.py`).
- SHAKE-128 (all of faest's H0–H5) ports on the shared Keccak-f core: leanVM's guest `KECCAK`
  row exposes the raw permutation, so the sponge is guest-side bookkeeping. The digest's
  even-lane half already verifies bit-exact in exec; the odd-lane cell layout of the row
  instruction is the one open porting detail (open question (c)).
- The write-once interpreter holds the whole run's memory image at ≈ 1 cell/cycle (32 B/cell):
  a full FAEST-128s exec run needs ≈ 100 GB — so even a SNARK-free single run is RAM-walled on
  commodity hardware. Chunks are also the memory strategy, not only the proof granularity.
- A single leaf claim cannot span a full FAEST verification; this is a structural finding, not
  an implementation gap.

**The design frame:** one leaf claim per verification chunk. Candidate boundaries and the
binding of chunks into exactly one final claim are the open questions below; nothing is
decided in this seed document.

## Open questions

### (a) Chunk boundary choice — TODO-owner

Status: not decided. The natural cuts the structure offers are (i) VOLE-instance level (one
chunk per repetition, 11 chunks for FAEST-128s with τ = 11, each ≈ one BAVC branch's leaf tree
+ conversion + QuickSilver share, ≈ 0.2–0.3B cycles and ≈ 17–27 GB of run image by the anchor),
(ii) BAVC-tree level (one chunk per unopened subtree, finer, more chunks, smaller image each),
and (iii) a stage split (tree/commit chunk vs the QuickSilver/AES-eval chunk). Measured ratios
from the genesis spike: the s-variants' tree width (2¹¹ leaves/repetition) is what dominates;
the f-variants sit at 2⁷–2⁸. Resolving this needs the owner's weight on exec-image size vs
claim count and a cost model of the per-chunk transcript binding — the chunk-chain binding is
open question (d), and the choice depends on it.

### (b) Write-once interpreter image strategy for chunk runs — TODO-owner

Status: the spike measured ≈ 1 committed cell/cycle (32 B/cell) with ~1.18M cells for the
prg₉ exec at 1.19M cycles. A 0.2–0.3B-cycle chunk run therefore wants 6–10 GB of write-once
image — plausible on a large-RAM machine as-is, but not on the spike's box. What resolving it
needs: either a leanVM-side "streaming/replayable image" knob (the executor's `Mem` is
currently whole-run), a chunk shape whose cells are mostly heap (heap vs frame mix changes the
image), or acceptance of the large-RAM requirement per chunk. Decision owner-side after (a).

### (c) Odd-lane row layout wall — TODO-owner

Status: leanVM's guest `KECCAK` row instruction exposes the raw permutation (no padding
added), and the spike verified the SHAKE-128 digest's even-lane half bit-exact in exec
(`guests/shake_*.py`). The odd-lane half of the digest does not match yet — the row's
odd/even cell layout (which lanes pair into which cells for `odd` / `out_odd`) is documented
in leanVM's zkDSL guide but not yet mastered in the FAEST port (the spike's `docs/
write-once-corner.md` and `docs/genesis-spike.md` mark where it stopped). What resolving it
needs: a small guest walking the row's lane-to-cell mapping exhaustively against a reference
Keccak implementation; measured cost ≈ nothing (the SHAKE load is ~0.2% of the cycle budget),
it is a porting-detail wall, not a budget wall.

### (d) How the combined claim binds to one final proof — TODO-owner

Status: the genesis spike found no upstream mechanism for child proofs of *custom* claim
guests: leanVM's aggregation tree verifies children of its own bytecode with fixed claim
pools (leanXMSS / leanSPHINCS / LeanDA), and the deferred-claim machinery evaluates one fixed
polynomial (the stacked bytecode). A FAEST chunk chain needs either (i) the chunked claim
itself as an upstream claim type (a guests/lean_faest.py with the coverage/claim-pool
plumbing and the formal transcription), or (ii) a generic "deferred custom claim" mechanism
upstream. What resolving it needs: the owner-side choice between (i) and (ii); (i) is the
proven-architecture path (the per-signature marginal cost ≈ the chunk cost, the same way
leanSPHINCS's 3,735-cycle marginal is priced), (ii) is more general but touches the vm's
soundness story harder. The spike's measured per-claim rows are the input to that choice.

## Explicitly out of scope (this seed)

- 192/256 family parameters in any vm-facing role.
- Formal (Lean 4) verification — parked by the owner after the spike.
- The upstream proposal draft and any GitHub hosting — owner decisions pending.
