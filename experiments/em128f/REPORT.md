# Measured FAEST-EM-128f results

These are historical paired-row measurements, distinct from publication validation.
The later [AES128_ENC complete proof](../aes128-instruction/full-proof/REPORT.md)
is a separate experiment; the failed attempts below remain unchanged.
Complete guest execution succeeded; complete proof generation did not. The CSV keeps
full-proof and baseline cells explicitly `unmeasured`.

## Complete signature predicate

| Measurement | Observed result |
| --- | --- |
| Warm native KAT verification | 1.128502530 ms; median of 7 batches of 200 after 32 warmups |
| Warm native independent verification | 1.120478490 ms; same sampling |
| Optimized KAT guest | 44,310,496 cycles; 11.194585126 s execution; one complete run |
| Compile / witness load | 4.517656399 s / 0.001445640 s |
| Python witness preparation | 0.791906872 s, separate from execution |
| Process wall / peak RSS | 15.980320953 s / 3,074,879,488 bytes |
| Committed witness | 889,192,448 words; 7,113,539,584 bytes; log committed 30 |
| Complete optimized proof / final bytes | Unmeasured; neither attempt produced a proof |
| Complete old-AES proof / overall speedup | Unmeasured |

Two positives and five freshly recomputed invalid witnesses used the general verifier;
four additional advice corruptions were rejected (11 tests). Five bounds checks passed.
SHAKE/Keccak tests covered all output lanes and padding boundaries. The C reference
is only a differential checker and preparation aid.

The 8 GiB proof attempt was OOM-killed during witness construction after 26.642877599 s.
A separately authorized one-thread 32 GiB / swap-0 / 900-second attempt was OOM-killed
after **896.773738901 s**, at `Prove bus / Bus leaves`; this was not a timeout.
Peak process RSS was 34,280,685,568 bytes, sampled tree RSS 34,281,615,360 bytes and
cgroup peak 34,359,738,368 bytes. One OOM kill and zero swap were recorded.
Host available memory started at 47,862,251,520 bytes and stayed above 18,719,686,656 bytes.
Witness construction completed in 11.368183309 s; commitment in 662.922178687 s.
The trace summary preserves completed and unfinished spans. Neither failed duration
is a successful proof time. Monolithic retries were stopped.

## Conditional BAVC root through two recursion levels

Four leaves cover parents `[2176,2240)`, `[2240,2303)` and physical commitments
`[0,64)`, `[64,128)`. Two first-level nodes and a second-level root form the positive
graph. Two extra diagnostic leaves enable mixed-input and forged-boundary tests.
A conditional leaf can validly prove a transition from forged state; the honest
predecessor must reject that boundary. All nine proof calls completed once.

| Stage | Cycles | Proving seconds | Process peak RSS bytes | Partial envelope bytes |
| --- | ---: | ---: | ---: | ---: |
| Seed 34 | 809,249 | 62.854449794 | 1,059,811,328 | 263,688 |
| Seed 35 | 815,193 | 62.452245465 | 1,060,089,856 | 263,592 |
| Commitment 36 | 884,275 | 64.512163823 | 1,083,879,424 | 265,976 |
| Commitment 37 | 822,820 | 62.636126057 | 1,060,106,240 | 261,352 |
| Left node | 409,801 | 55.949334284 | 710,033,408 | 267,064 |
| Right node | 410,725 | 55.526440164 | 712,101,888 | 265,368 |
| Second-level root | 414,927 | 58.968743546 | 781,991,936 | **278,696** |

Root size is 278,112 VM-proof bytes plus a 584-byte envelope, not a sum of intermediates.
Final VM verification took 0.071395957 s; deferred bytecode evaluation 0.060660450 s,
with all 23 deferred coordinates nonzero. Child proofs are checked inside the guest;
host replay supplies constrained advice.

Maximum cgroup peak was 1,090,985,984 bytes, swap zero. The seven positive process
wall times sum to 440.164915890 s: a sum of serial processes, **not a contiguous online
elapsed run**. Python preparation for four normal and two diagnostic inputs took
0.123152167 s. The bounded checkpoint's 30 measured stages used 868.412171015 s,
including setup, repaired compile failures and tests. Every process used 8 GiB /
900 seconds / swap 0, serial, one thread. Proving includes internal execution;
commands also perform a preflight execute.

Eight preflight and 25 recursive tests passed: missing/reordered/mixed chunks,
incompatible state boundaries, fake completion/count, altered output/proof bytes,
changed expected inputs, and rejection by the original full verifier.
The seed prefix, remaining commitments, hcom, VOLE, consistency, EM, final Fiat–Shamir
and complete coverage are **not proven by this root**. Those computations execute in
the monolithic guest; split integration remains unfinished.

## Identities and environment

- Full source SHA256: `649405187462ef0e58a93b4325ce717287a38bdd805094d17786230942a60ef4`.
- Full bytecode IV: `c69c9e3398fd0c696c2eafe0cf9241592e005cf52de5fb5146e2eeaa65a5fa99`.
- Partial source SHA256: `81f96b2164bb54ca375081951fdc4a946af08ffaa2e67a5eb238c0296f225918`.
- Partial bytecode IV: `54b9d2387993ea9a96da41f1c21e8a0aff3b861a70c917bff1d10b1dadd33762`.
- Root public input: `4ca7af3c517445ed669b82ed7396dfce62c82721364d350194058d868c1ad6f4`.
- Root SHA256: `cb422f90571625189b5d0ce5dff5014199c53e5386a350e215f212d158ec2f4e`.
- Host: AMD Ryzen 9 PRO 8945HS, 8 cores / 16 logical CPUs, RAM 65,081,446,400 bytes,
  Linux 7.2.15, x86-64, glibc 2.43. Release thin LTO, one codegen unit; stable prover
  one thread, log-inverse-rate 1. All measured clocks are monotonic.

Earlier prefix-only and two-seed-tile results remain separately labeled in the CSV.
Different common bytecode profiles cannot concatenate their proofs. There is no
full-signature extrapolation, alternate parameter/hash/ISA or signing-throughput result.
