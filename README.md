# leanFAEST

An experimental FAEST verifier and claim-type investigation for leanVM. The current
implementation targets **FAEST-EM-128f v3** with checked paired-row AES lookups,
SHAKE128 and the original reference parameters. It makes no ISA changes.

A separate [AES128_ENC prototype](experiments/aes128-instruction/README.md) carries
a local leanVM opcode patch and proves single-block AES with the stable prover.
It is not integrated into the complete signature guest.

**The complete signature predicate executes; a complete FAEST proof is still missing.**
Native verification, guest execution, verified partial proofs and failed full-proof
attempts are distinct results. This repository is not affiliated with the FAEST or
leanEthereum teams, and claims neither production readiness nor formal soundness.

## Current measured result

| Scope | Result on the original experiment host |
| --- | --- |
| Native full verification, warm KAT | 1.1285 ms, median of 7 batches of 200 |
| Optimized complete guest execution | 44,310,496 cycles; 11.1946 s; 3.075 GB process peak RSS |
| Full guest validation | KAT and independent vector accepted; message/key/signature changes rejected with fresh advice |
| Complete proof | None produced: 8 GiB and authorized 32 GiB attempts were OOM-killed |
| Conditional partial BAVC root, two recursion levels | Verified; 278,696 bytes; root proving 58.9687 s, excluding children/setup |
| Complete old-AES baseline / overall speedup | Unmeasured |

The partial root covers only the seed-tree-to-leaf-commitment boundary. Its incoming
seed prefix is not proven, and it is rejected as complete signature coverage.
The earlier AES-only `7997.975 -> 1317.975` figures are not full-signature performance.
Detailed timing, memory, input hashes and limitations are in the
[EM-128f report](experiments/em128f/REPORT.md) and
[measurement CSV](experiments/em128f/evidence/results.csv).

## Reproduce and inspect

Start with [the optimized experiment README](experiments/em128f/README.md): pinned
dependencies, native/guest tests, and verification of the archived partial proof.
Default procedures generate no proofs and use serial bounded processes. Original
local workspaces, large witnesses and compiled artifacts are not required.

- [Implementation and tests](experiments/em128f/): general verifier, checked witness
  preparation, native differential controls and partial recursion.
- [Input provenance](experiments/em128f/inputs/manifest.json) and
  [third-party notices](experiments/em128f/THIRD_PARTY.md).
- [Review status](experiments/em128f/REVIEW.md): independent review remains outstanding;
  the required local review-panel tool was unavailable.
- [SPEC.md](SPEC.md) and [ROADMAP.md](ROADMAP.md): the earlier design framework and
  open work; the experiment does not make those questions completed results.
- [Genesis spike](docs/genesis-spike.md), existing `guests/`, `scripts/`, `harness/`
  and `faest_instrument/`: preserved historical work. Native-counter cycle estimates
  there describe the old AES path, not measurements of the optimized full verifier.

The next gap is split coverage through hcom, VOLE, consistency/EM and final
Fiat–Shamir acceptance, then complete recursive coverage and final proof verification.
An overall speedup requires both optimized and baseline proofs under comparable settings.

## Acknowledgements

The FAEST scheme and `faest-sign/faest-ref` supply reference algorithms and public
vectors. `leanEthereum/leanVM` supplies the zkVM, compiler and aggregation architecture.
Pinned source revisions and applicable upstream notices accompany the experiment.
