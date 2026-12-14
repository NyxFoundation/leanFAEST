# Source provenance and third-party notices

The source is a curated snapshot of an uncommitted isolated local experiment based
on empty baseline `e6a4e60`, which is not a public source revision.
`provenance.json` records original and published per-file SHA256 hashes. Path
adaptations use local pinned dependencies; generated guest identities are checked.

| Source | Use | License treatment |
| --- | --- | --- |
| [faest-ref](https://github.com/faest-sign/faest-ref/tree/d2f15dd7ff570ec00adb5bf0ceec4296a7d2109f) | v3.0.4 C reference, public KAT, BAVC/VOLE/EM arithmetic port and byte semantics | MIT notice in `licenses/faest-MIT.txt`; fetched source retains notices |
| [leanVM](https://github.com/leanEthereum/leanVM/tree/05d8a464e96ee79132fdfc3ca9323ea6b427f76f) | Compiler, prover/verifier, aggregation Rust modules and recursive guest template | MIT / Apache-2.0 notices in `licenses/`; fetched dependency unchanged |
| [leanFAEST](https://github.com/NyxFoundation/leanFAEST/tree/f8bb6337d1193f5a9cfe514d94dfcdb7499ba392) | AES/Keccak Python helpers, old AES guest prefix and KAT triple | Same-repository owner-authorized reuse; no new repository-wide license |
| Local paired-row experiment | Original AES helper SHA256 `4a100e6d0d37d49dcd925a7541db66fee50fd5ca063ce99ca185473`; no Git revision | Owner-authorized local code; consumed prefix retained, synthetic workload omitted |
| Python cryptography | Native AES differential checker, version 49.0.0 | External dependency, not vendored or trusted in guest |

The repository had no top-level project license at curation time. This change does
not choose one. Upstream notices and grants continue to apply to their code and
adaptations. This document makes no new blanket license grant for other source.

Only public keys, messages and signatures are included. Secret keys were not retained;
the original secret-bearing KAT record is excluded. Machine paths, private orchestration
metadata, dependency/build trees, binaries, full traces and large witnesses are excluded.
