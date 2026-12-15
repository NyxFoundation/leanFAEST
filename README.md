# leanFAEST

An experimental FAEST verifier and claim-type investigation for leanVM. The current
implementation targets **FAEST-EM-128f v3** with checked paired-row AES lookups,
SHAKE128 and the original reference parameters. It makes no ISA changes.

A separate [AES128_ENC prototype](experiments/aes128-instruction/README.md) carries
a local leanVM opcode patch and proves single-block AES with the stable prover.
The [complete guest execution A/B](experiments/aes128-instruction/full-exec/REPORT.md)
also uses that opcode for PRG calls; complete-signature proving with the opcode
remains unmeasured.

**The complete signature predicate executes; a complete FAEST proof is still missing.**
Native verification, guest execution, verified partial proofs and failed full-proof
attempts are distinct results. This repository is not affiliated with the FAEST or
leanEthereum teams, and claims neither production readiness nor formal soundness.

## Current measured result

| Scope | Result on the original experiment host |
| --- | --- |
| Native full verification, warm KAT | 1.1285 ms, median of 7 batches of 200 |
| Optimized complete guest execution | 44,310,496 cycles; 11.1946 s; 3.075 GB process peak RSS |
| Paired-row → AES128_ENC complete execution A/B | 44,310,496 → 15,237,764 steps (65.6114% fewer); 11.4570 → 2.0709 s executor time; 3.1002 → 1.3695 GB process peak RSS |
| Full guest validation | KAT and independent vector accepted; message/key/signature changes rejected with fresh advice |
| Complete proof | None produced: 8 GiB and authorized 32 GiB attempts were OOM-killed |
| Conditional partial BAVC root, two recursion levels | Verified; 278,696 bytes; root proving 58.9687 s, excluding children/setup |
| Complete old-AES baseline / overall proof speedup | Unmeasured; the A/B uses the optimized paired-row baseline |

The A/B has one positive sample per variant, with profiling enabled, plus six
rejection controls. Its 2.90794× step ratio is execution-only: one AES opcode also
requires auxiliary proof rows. It does not measure proving speed or memory.

| Single-signature control | Steps | Executor | Proving | Saved proof | Verification |
| --- | ---: | ---: | ---: | ---: | ---: |
| leanXMSS | 18,056 | 7.966 ms | 4.652244 s | 223,872 B | 28.074 ms |
| leanSPHINCS | 21,081 | 9.130 ms | 7.157278 s | 232,736 B | 29.520 ms |

These [controls](experiments/single-signature-controls/REPORT.md) each produced one
proof and verified it in a separate process on the same recorded host, using the
same pinned leanVM revision, stable prover and one thread. They use unpatched
leanVM, different hashes, guests, padding and statement bindings; XMSS uses a
benchmark pruned key. Their public claim binds `(pk, message)` while FAEST also
binds the concrete signature. Controls used 32 GiB/900 s caps per case; the A/B
used 8 GiB/120 s per run and enabled profiling. Neither table establishes a
like-for-like cryptographic comparison or a FAEST proof-speed ratio.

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
- [Full execution archive and reproduction](experiments/aes128-instruction/full-exec/REPORT.md)
  and [control proof verification](experiments/single-signature-controls/README.md).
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
