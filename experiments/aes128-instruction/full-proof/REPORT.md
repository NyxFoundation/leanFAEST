# AES128_ENC full-signature proving: bounded ladder

**The complete FAEST-EM-128f v3 KAT proof was produced under 32 GiB and accepted by a separate verifier process.** Proving took **1,601.644901759 s**; the proof is **343,440 bytes**; verification took **0.142623861 s**. The 8 GiB rung failed during the initial NTT. Both mutated-signature controls rejected. This is a complete full-signature measurement, including the final Fiat-Shamir predicate and public binding.

Measured on 2026-12-15, original host `adust`, AMD Ryzen 9 PRO 8945HS, Linux `7.2.15+kali-amd64`, Rust `nightly-2026-08-18`. Base: leanfaest `c8983c6bb4d185989e318cfc09f510db2d7552d4`; local branch `measure/aes128-full-proof`. VM: unchanged `05d8a464e96ee79132fdfc3ca9323ea6b427f76f` plus the archived 21 AES patches, revalidated before build. Stable prover, one thread, `low_memory=false`, `log_inv_rate=1`, swap disabled, serialized runs. No upstream source, statement, constraint, proof parameter or guest witness stream was changed; no host acceptance advice was added.

## Each measured rung

Caps and deadlines were fixed in [PLAN.md](PLAN.md) before running: 8 GiB / 1,800 s, then only with attributable stopping evidence 32 GiB / 3,600 s, once each. Inspection limits were 8 GiB / 180 s. Process wall includes compilation; prover time above starts at the sole `cpu::prove` call. Bytes below are exact kernel `wait4` RSS and cgroup `memory.peak` readings.

| Run | Process wall, s | Peak RSS, bytes | Cgroup peak, bytes | oom_kill | Measured outcome |
| --- | ---: | ---: | ---: | ---: | --- |
| Paired layout inspection | 16.414176085 | 3,070,595,072 | 3,080,740,864 | 0 | Complete guest execution and layout |
| Opcode layout inspection | 6.622082828 | 1,340,936,192 | 1,348,009,984 | 0 | Complete guest execution and layout |
| Opcode proof, 8 GiB | 66.911138726 | 8,569,143,296 | 8,589,934,592 | 1 | SIGKILL at `Prove:Commit:NTT`, `log_domain=24`, `lanes=47` |
| Opcode proof, 32 GiB | 1,606.350752231 | 17,695,096,832 | 17,734,946,816 | 0 | Complete proof, later verified |
| Historical paired proof, 32 GiB | 896.773738901 | 34,280,685,568 | 34,359,738,368 | 1 | SIGKILL at `Prove:Prove bus:Bus leaves` |

No rung timed out. All new runs recorded zero cgroup swap peak and one observed child thread. The 8 GiB run completed witness construction before its initial NTT hit the cap; its exact unfinished span and the escalation decision are retained. The successful rung's peak was **16.479843 GiB RSS / 16.516956 GiB cgroup**. Total cumulative proof-attempt wall time was **1,673.261890957 s (27 min 53.262 s)**. No further proof attempt was made.

## Witness, rows, columns and projections

The same 15,443 input field words in 13 checked witness streams (101,676-byte JSON) feed both guests. Complete execution returned with matching public cells and zero unwritten reads. Row counts and public layout dimensions were measured; the following array payload sizes follow deterministically from those dimensions and the pinned implementation.

| Quantity | Paired guest on patched VM | AES128_ENC guest |
| --- | ---: | ---: |
| Executed VM instructions | 44,310,496 | 15,237,764 |
| Used / padded memory cells | 47,361,266 / 67,108,864 | 15,299,426 / 16,777,216 |
| Logical trace-row payload, bytes | 1,057,413,176 | 358,979,568 |
| Logical / separately committed columns | 521 / 426 | 521 / 426 |
| Placed field words before lane padding | 882,869,575 | 390,530,048 |
| Committed field words / lanes | 889,192,448 / 53 | 394,264,576 / 47 |
| Announced stack log / NTT domain log | 30 / 25 | 29 / 24 |
| Witness stack payload | 6.625 GiB | 2.9375 GiB |
| Initial encoded codeword payload | 13.25 GiB | 5.875 GiB |
| Commit live-buffer lower bound | 20.875 GiB | 9.3125 GiB |
| Bus-leaves live-buffer lower bound | 34.577622 GiB | 14.520004 GiB |

[tables.csv](evidence/tables.csv) records executed rows, padded rows, widths and committed words for all nine tables. The opcode executes 22,802 AES calls, requiring 228,020 AES round rows (padded to 262,144, 241 columns) and 136,812 AES packing rows (padded to 262,144, 71 columns). Both inspections use the patched VM, including its dormant AES columns for the paired guest; those add 327 placed words versus the old unextended layout, without changing the historical 6.625 GiB lane-rounded stack or the 44,310,496 instruction count.

Projection formulas: `q = committed_words * 8`; initial codeword `= 2q`; Merkle leaves `= 2^log_domain * 32`; full Merkle tree `= (2^(log_domain+1)-1) * 32`. Bus leaves are the three pinned block layouts' padded row totals, stored as 16-byte extension-field elements. Commit lower bound is `q + codeword + Merkle leaves`; bus-leaves lower bound adds the full Merkle tree and all three leaf arrays. These exclude scratch space, virtual columns, allocator retention and other buffers, so they are **not measured RSS predictions**. Trace payload excludes vector spare capacity, bytecode counters, memory cells and allocator overhead. The 9.3125 GiB commitment bound explains why 8 GiB cannot fit this unchanged configuration.

## Completed phases and historical comparison

| Prover span, seconds | Opcode at 32 GiB | Historical paired at 32 GiB |
| --- | ---: | ---: |
| Execute program | 1.926190 | 11.187961 |
| Build witness | 55.392427 | 11.368183 |
| Commit, including NTT | 286.151702 | 662.922179 |
| Initial NTT, within Commit | 260.066303 | 607.038444 |
| Bus leaves | 376.707270 | Unfinished at OOM |
| Bus GKR | 218.948762 | Not reached |
| Prove bus, including its subspans | 606.049986 | Unfinished at OOM |
| Prove constraints | 135.126983 | Not reached |
| Keccak reduction | 1.451929 | Not reached |
| PCS opening | 515.492972 | Not reached |

Nested durations overlap; do not sum every table row. The opcode passed the baseline's failing Bus leaves phase and completed opening. Witness construction became slower even though execution, commitment size and NTT time decreased. The historical 896.774-second failure is not a completed proving-time denominator; its process wall also contains a redundant preliminary guest execution that the new proof harness omits. No full-proof speedup ratio is claimed. The paired layout inspection overlapped a 2.30-second Clippy check, so its elapsed time is diagnostic only; proving attempts had no concurrent worker-started build, test or second prover. These are single measurements on a shared host.

## Proof verification and negative controls

The separate verifier accepted the saved proof against the full recompiled guest and the expected binding `fb0e121a0ca310ff3254935ec514098df1dc10d6e830dcfbad700549e878f825`. Verification itself took 142.623861 ms; its whole process took 4.778482200 s, peak RSS 685,600,768 bytes, cgroup peak 693,018,624 bytes. Proof SHA-256: `d423403401b0fdfb02b4c916b77be38c93158b6df4b37c546b62116fc46c4a59`.

For `signature[1814] ^= 1`, using the archived regenerated streams and recomputed binding `8c4214175ee4edb34a74fa6c088bfa4151740ac666223def1177b51b3f95efc3`, the separate verifier rejected the original proof in 1.829987 ms. A separate full guest execution also rejected at `main (line 975)`, exactly `assert chall_3_computed[byte] == signature[4134 + byte]`. The altered signature was therefore rejected at the final Fiat-Shamir predicate, rather than merely failing stale witness data or the original digest. No modified-signature proof was claimed.

## Published artifacts and validation

[results.csv](evidence/results.csv), [layout.csv](evidence/layout.csv), [tables.csv](evidence/tables.csv), [phases.csv](evidence/phases.csv), [commands](COMMANDS.md), [proof](evidence/prove-32g.proof), path-normalized command arrays, raw stdout/stderr and resource records are published here. Large per-second sample logs and duplicate derived summaries are excluded; [sample-summary.json](evidence/sample-summary.json) retains their checked counts, thread/swap maxima and original hashes. [publication.json](publication.json) records exclusions and normalization; the original and published hash manifests distinguish measured artifacts from delivery changes.

[identity.json](evidence/identity.json) pins the measured source, patch, binary, input and binding hashes. [validation.json](evidence/validation.json) is the original local validation result, including the now-omitted raw samples and build artifacts. Current `validate.py` checks the published archive read-only without those local artifacts; its `--prepared` mode also checks regenerated inputs and guests. The Rust harness, pre-run plan, proof and measured values are unchanged. Python wrapper changes only redirect new outputs and separate archive validation from local build identities.

The 343,440-byte proof is small enough to retain directly. Verify it with [COMMANDS.md](COMMANDS.md); verification generates no proof. Independent review and formal verification remain absent, no security level or coverage percentage is claimed, and these single samples do not establish a timing distribution. [The repository review record](../../../docs/review-status.md) discloses publication checks and reviewer availability. Third-party notices remain those of the [opcode experiment](../THIRD_PARTY.md) and [full guest](../full-exec/THIRD_PARTY.md).
