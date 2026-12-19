---
title: "Proposal: register leanFAEST as a claim type in leanVM"
last_updated: 2026-12-17
tags:
  - leanfaest
  - upstream
  - leanvm
  - proposal
status: DRAFT — not sent anywhere (owner decision pending)
---

# Proposal: register leanFAEST as a claim type in leanVM

> Historical, unsent guest-only proposal. Its projections and proposed integration
> are not completed results. Use the [current measurements](../README.md) and
> [design status](design-review.md) for the later opcode experiment and open work.

Dear leanEthereum / leanVM team,

We have prototyped FAEST verification as a lean-style claim verifier and would like to propose
registering **leanFAEST** as a claim type in leanVM's aggregation tree, following the same
pattern as leanSPHINCS and leanXMSS. The guest verifier, the aggregation-guest claim-pool entry,
and the coverage-slot plumbing are the only integration points. **Nothing-but-guests: the base
variant and both f/EM variants need no interpreter change.**

## What is proposed

- A guest verifier `guests/lean_faest.py` in the leanFAEST repository, verifying a FAEST claim
  in the same bytecode shape leanVM's aggregation tree already runs, and a claim-pool + coverage
  entry for FAEST's `(pubkey, message)` pairs. The vm consumes the FAEST claim exactly like a
  leanSPHINCS claim: an opaque verified piece with a coverage slot, checked through its digest
  chain into the tree's statement.
- The guest is delivered chunked: one leaf claim per ~1M-cycle tile (the vm's existing 2-to-1
  recursion binds the tiles to the repetition-level claim), so the claim type rides leanVM's
  existing aggregation machinery with no new proof system and no new opcodes.
- The binding across chunks follows the FAEST verifier's own transcript: per-chunk, the sponge
  state entering and leaving plus the chunk's challenge digest; per claim, the final
  `chall_3' == chall_3` equality. The aggregation guest performs one hash over the note's
  per-chunk fields — the vm's guest gains no FAEST field arithmetic.

## Position scope: binary-field schemes

The clean fit above rests on FAEST being **binary-field-only**: GF(2⁸) for the AES/OWF layer
and GF(2¹²⁸) for VOLE/QuickSilver. Everything maps to the vm's native carry-less MUL/XOR
(with table lookups as DEREF) with no prime-field emulation; the only adaptation is a linear
basis change between FAEST's GF(2¹²⁸) reduction polynomial and the vm's tower field. The
instrumented native KAT runs give the guest's field work as exact counts — 21,017 + 1,121
GF(2¹²⁸) multiplications per claim for the f-variants, 17,017 + 721 for the EM variants —
≈ 0.01% of even the smallest modeled claim total (see Evidence); those counts measure the
QuickSilver field work, not the basis change, whose in-vm cost is unmeasured. The claim-type
pattern therefore generalizes to **other binary-field candidates** (GF(256)-based syndrome /
MPC-in-the-Head schemes, MQ-type systems over GF(16)ⁿ or GF(256)). **Prime-field or
ring-based candidates would need integer-multiplication emulation on this carry-less vm —
an unmeasured cost this proposal does not quantify.** This section states the scope of the
registration pattern proposed here — what it is for — and is not a commitment about other
schemes.

## Evidence

Numbers below are labeled by how they were produced; the sources are the committed
measurement documents — the genesis spike report (`docs/genesis-spike.md`), the design review
(`docs/design-review.md`), and the validation measurements (`docs/verification.md`) — together
with the guest files, the exec harness, the instrumented reference build, and the pinned KAT
artifacts in the same repository:

- **Exact native KAT counts.** All four 128-bit variants verify through faest-ref against the
  pinned KATs, and the instrumented build (`faest_instrument/`) counts their operations
  exactly: per claim, AES-128 key schedules 6,753–67,452 and block encryptions 22,666–337,557
  (EM-128f: 6,759 + 22,666 = 29,425 AES-equivalents; 128s: 67,452 + 337,557 = 405,009);
  774–6,772 Keccak-f[1600]; and the GF(2¹²⁸) multiplication counts of § Position scope.
  Counts, not estimates.
- **Measured in-vm: the two 16-unit prg tiles.** The prg₄ tile — 16 units, each one key
  schedule + 4 AES-128 encryptions — runs bit-exact against the reference AES inside leanVM
  exec mode in 549,990 cycles, and the prg₉ tile (16 units of 1 key schedule + 9 block
  encryptions, the 9-block VOLE-leaf-expansion shape) in 1,189,828 cycles; the write-once
  image is ≈ 1 cell/touched cycle at 32 B/cell (547,572/549,990 and 1,184,210/1,189,828).
- **Measured in-vm: the same tiles proved.** The two tiles prove on the current leanVM with
  unchanged cycle counts (1.00×), in 10–30 s each at 1–2 GiB peak RSS (one prg₉ re-run at
  33.6 s under box load) with 280–293 KiB proofs (stable prover, log-inverse-rate 1);
  committed image 24.7–26.8× the touched cells. The claim-chain baselines are measured on
  the same box: the leanSPHINCS aggregation marginal 3,735 cycles/claim (706 for leanXMSS).
- **Measured in-vm: the transcript hash layer.** The SHAKE-128 sponge ports on the shared
  Keccak-f core (the guest row exposes the raw permutation; nothing in leanVM's protocol
  changes); the digest's even-lane half verifies bit-exact in exec, the odd-lane cell layout
  is the one open porting detail (guest-side only).
- **Fitted per-op anchors.** The per-encryption and per-key-schedule costs of the current
  guest are fitted from the two measured tile totals: ≈ 7,998 vm cycles/encryption and
  ≈ 2,384/key schedule (the rounded anchors reproduce the two measured tile totals to
  within 26 and 28 cycles, ≈ 0.005% and 0.002%).
- **Modeled per-claim totals (no whole claim measured).** No whole FAEST claim has been run
  in the vm end-to-end; the per-claim figures are modeled as the exact native
  AES-equivalent count × the fitted anchors. At the exact anchors (the design review's
  recomputation): FAEST-EM-128f ≈ 0.20B vm cycles (~200 tiles), FAEST-128f ≈ 0.29B
  (~290 tiles), FAEST-EM-128s ≈ 1.96B (~2,000 tiles; ≈ 450 MB of proof material),
  FAEST-128s ≈ 2.86B (~2,860 tiles; ≈ 660 MB of proof material). Genesis reports the same
  model as anchor-spread ranges: 0.17–0.24B / 0.24–0.34B / 1.7–2.4B / 2.4–3.4B vm cycles.
  Dividing those stated ranges by the measured 3,735-cycle leanSPHINCS aggregation
  marginal gives the derived per-claim ratios — ≈ 45,000–64,000× (EM-128f),
  ≈ 64,000–91,000× (128f), ≈ 455,000–643,000× (EM-128s), ≈ 643,000–910,000× (128s) —
  quoted per-claim, derived not measured, with the existing aggregation machinery binding
  the ~200–2,860 tiles per claim as with the existing schemes.

## Performance envelope and the AES bottleneck

The decomposition below is a modeled share statement, built from the exact KAT op counts and
the fitted tiles/anchors in § Evidence — not measured on a whole claim: **~98%** of the
modeled cycles is the AES-PRG VOLE expansion (T-table S-box + Boolean bit-pin; fitted
≈ 7,998 vm cycles/encryption, ≈ 8,000 per AES block-equivalent incl. the key schedule at
≈ 2,384), hashing ≈ 0.2% (SHAKE-128 on the shared Keccak-f core; exact counts 774–6,772
per claim), and the QuickSilver field work the exact 17.7k–22.1k multiplication counts.
What *was* measured directly is the tile layer: under SNARK proving the tiles' cycle counts
are unchanged (549,990 and 1,189,828, 1.00×), the committed image scales 24.7–26.8× over the
exec image, and the ~1M-cycle tiles prove in 10–30 s at 1–2 GiB peak RAM with 280–293 KiB
proofs (`docs/verification.md`). One leanFAEST-EM-128f claim is **modeled** at
≈ 0.17–0.24B vm cycles — derived ≈ 45,000–64,000× the measured 3,735-cycle leanSPHINCS
aggregation marginal, not a measured end-to-end claim.

Honestly stated: FAEST's native advantages (AES-NI verification speed, modest signature
size) do not survive the zkVM wrapper. The modeled bottleneck is **in-vm AES**, and the one
lever that would move its cost by orders of magnitude is an **AES gate/instruction for
leanVM** — the same pattern the vm's Keccak layer already uses (a GKR-proven circuit after
Hashcaster's per-permutation batch structure). As the arithmetic only: at a hypothetical
~30 cycles per block-equivalent, the *AES share alone* of a modeled EM-128f claim drops to
≈ 0.9M cycles (29,425 AES-equivalents × 30). That hypothetical does not establish a whole
claim or any single-leaf fit: the non-AES work (the tree/convert combine — unmeasured at
full repetition scale, its recipe profiled only on a small guest), the field work, the
transcript hashes, and the vm-side AES circuit itself are unmeasured at that cost, and no
such instruction exists. We position this explicitly as an **optional, separate upstream
research item** outside this proposal's registration ask (the same precedent as the
image-streaming knob; neither is required for the claim type above). The AES load itself is
well studied in the zk-proving literature; the cost curve drops the moment the block cipher
becomes a vm primitive.

## Optional separate item (not required for leanFAEST)

The write-once interpreter holds the whole run's image (≈ 1 committed cell/cycle at 32 B/cell;
measured). For chunked FAEST claims this is fine (a tile's image ≈ tens of MB, a repetition's
≈ 0.4–9 GB, modeled). For *single-run, full-claim* verification of the s-variant — not required
by this proposal — a streaming/segmented image mode would let the executor replay memory
segments instead of materializing the whole write-once image (the modeled FAEST-128s image
≈ 100 GB, against this 60 GB box). We'd be interested in whether such an image-handling knob fits leanVM's roadmap; it
is independent of the claim-type registration above.

## Honest limitations

- Per-claim cycle scale: the modeled per-claim totals place FAEST verification in the vm at
  derived ≈ 45,000–910,000× the measured 3,735-cycle leanSPHINCS claim marginal across the
  variants (no whole claim measured end-to-end). The claim type is a post-quantum
  signature-aggregation target, not a drop-in throughput story.
- Memory profile: the chunked design trades claim counts for run-image size; the images per
  repetition chunk are GB-scale, per tile MB-scale. Large-RAM hosts are needed for the
  repetition chunks' exec runs (modeled ≈ 0.4–9 GB) and for any full-run confirmation
  attempts.
- The SHAKE-128 odd-lane row layout: the digest's even-lane half already verifies bit-exact
  in the vm; the odd-lane cell layout of the row instruction is the one porting detail left,
  guest-side only, with no vm change expected.
- Spec status: draft v0; the protocol decisions recorded in our spec's open-questions sections
  are being resolved with the measurement plan above. Not affiliated with the FAEST team or
  the leanEthereum team; the referenced faest-ref and leanVM code remain theirs.

## Where to look

Repository (public): https://github.com/NyxFoundation/leanfaest — `docs/genesis-spike.md`
(the measurements), `docs/design-review.md` (the approved chunked-claim design), `docs/
verification.md` (the validation measurements), `guests/` (the bit-exact exec guests),
`faest_instrument/` (the instrumented reference build with the op counters), and the pinned
KAT triples in `artifacts/`.
