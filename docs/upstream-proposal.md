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
(with table lookups as DEREF) with no prime-field emulation; the only adaptation was a linear
basis change between FAEST's GF(2¹²⁸) reduction polynomial and the vm's tower field — measured
at ~22k multiplications per claim (~0.2% of the claim's cycles), negligible. The claim-type
pattern therefore generalizes to **other binary-field candidates** (GF(256)-based syndrome /
MPC-in-the-Head schemes, MQ-type systems over GF(16)ⁿ or GF(256)). **Prime-field or
ring-based candidates would need integer-multiplication emulation on this carry-less vm and
face an order-of-magnitude cost penalty.** This section states the scope of the registration
pattern proposed here — what it is for — and is not a commitment about other schemes.

## Evidence

All numbers are measurements, not estimates — recorded in the two documents below (the genesis
report and the design review; both committed in our public repository, with the guest files, the
exec harness, the instrumented reference build, and the KAT artifacts):

- The AES-PRG leaf-commit guest runs bit-exact inside leanVM exec mode: one key schedule + 4
  AES-128 encryptions in 549,990 cycles, and the 9-block VOLE-leaf expansion in 1,189,828
  cycles (≈ 8.0k cycles per encryption, ≈ 2.4k per key schedule; ≈ 1 committed cell/cycle at
  32 B/cell — measured twice).
- The leaf-tile claims prove on the current leanVM: a ~1M-cycle tile proves in 10–30 s at
  1–2 GiB peak RSS with a 280–293 KiB proof (stable prover, log-inverse-rate 1); the committed
  set is ~25× the touched cells, in the same band as leanVM's own guests.
- The transcript hash layer ports on the shared Keccak-f core (the guest row exposes the raw
  permutation; nothing in leanVM's protocol changes).
- Per-claim costs from the verified KATs: FAEST-EM-128f ≈ 0.20B vm cycles (~200 tiles),
  FAEST-128f ≈ 0.29B (~290 tiles); FAEST-128s ≈ 2.86B (~2,860 tiles; ~450–660 MB of proof
  material). Per-AES-block economics: FAEST ≈ 8.0k cycles vs leanSPHINCS claims at 3.7k/cycle,
  so the honest comparison is FAEST ≈ 100–250× a leanSPHINCS claim per verification for the
  f/EM variants, ~700× for the s-variant — quoted per-claim, with the aggregation marginal
  being the chunk cost as with the existing schemes.

## Performance envelope and the AES bottleneck

The measured decomposition of a claim's vm cycles (the genesis spike and the verification
runs, both bit-exact against the reference AES): **~98%** of the cycles is the AES-PRG VOLE
expansion at ~8,000 cycles per AES block in the current guest (T-table S-box + Boolean
bit-pin; ≈ 7,998 cycles/encryption and ≈ 2,384/key-schedule anchors), hashing ≈ 0.2%
(SHAKE-128 on the shared Keccak-f core), and the QuickSilver field work ≈ 22k multiplications
per claim. Under SNARK proving the cycle count is unchanged and the committed image scales
25–27× over the exec image, with the ~1M-cycle tile proofs at 281–293 KiB and 1–2 GiB peak
RAM (`docs/verification.md`). One leanFAEST-EM-128f claim ≈ 0.17–0.24B vm cycles — ≈ 57,000×
a leanSPHINCS claim as measured today.

Honestly stated: FAEST's native advantages (AES-NI verification speed, modest signature
size) do not survive the zkVM wrapper. The single critical bottleneck is **in-vm AES**, and
the one lever that changes orders of magnitude is an **AES gate/instruction for leanVM** —
the same pattern the vm's Keccak layer already uses (a GKR-proven circuit after
Hashcaster's per-permutation batch structure). At ~30 cycles per block, a FAEST-EM-128f
claim collapses to ≈ 0.9M cycles — a single leaf, within a few hundred × of a leanSPHINCS
claim. We position this explicitly as an **optional, separate upstream research item**
outside this proposal's registration ask (the same precedent as the image-streaming knob;
neither is required for the claim type above). The AES load itself is well studied in the
zk-proving literature; the cost curve drops the moment the block cipher becomes a vm
primitive.

## Optional separate item (not required for leanFAEST)

The write-once interpreter holds the whole run's image (≈ 1 committed cell/cycle at 32 B/cell;
measured). For chunked FAEST claims this is fine (a tile's image ≈ tens of MB, a repetition's
≈ 0.4–9 GB). For *single-run, full-claim* verification of the s-variant — not required by this
proposal — a streaming/segmented image mode would let the executor replay memory segments
instead of materializing the whole write-once image (a FAEST-128s run peaks ≈ 100 GB on this
60 GB box). We'd be interested in whether such an image-handling knob fits leanVM's roadmap; it
is independent of the claim-type registration above.

## Honest limitations

- Per-claim cycle scale: FAEST verification in the vm is two to three orders of magnitude
  more expensive than the leanSPHINCS claim verification. The claim type is a post-quantum
  signature-aggregation target, not a drop-in throughput story.
- Memory profile: the chunked design trades claim counts for run-image size; the images per
  repetition chunk are GB-scale, per tile MB-scale. Large-RAM hosts are needed for the
  repetition chunks' exec runs (~0.4–9 GB) and for any full-run confirmation attempts.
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
