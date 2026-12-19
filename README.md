# leanFAEST

An experimental **FAEST-EM-128f v3 verifier for leanVM**. The complete signature
predicate, including final Fiat–Shamir acceptance and binding of `(pk, message,
signature)`, has produced a proof with the local **AES128_ENC prototype**; a separate
verifier process accepted the saved proof. The opcode is carried as 21 pinned local
patches, with no upstream leanVM changes. This project is unaffiliated with FAEST
and leanEthereum.

## One-signature measurements

Seconds below are the recorded operation times, excluding compilation. Each row
has one positive sample on AMD Ryzen 9 PRO 8945HS; FAEST execution and proving are
separate runs. The FAEST execution A/B includes profiling and is **execution-only**.

| Guest | Executed VM steps | Execution, s | Proving, s | Saved proof, bytes | Verification, s |
| --- | ---: | ---: | ---: | ---: | ---: |
| FAEST, optimized paired-row AES | 44,310,496 | 11.457025660 | OOM; no proof | — | — |
| FAEST, AES128_ENC | 15,237,764 | 2.070892429 | 1,601.644901759 | 343,440 | 0.142623861 |
| leanXMSS control | 18,056 | 0.007966355 | 4.652244349 | 223,872 | 0.028073654 |
| leanSPHINCS control | 21,081 | 0.009130071 | 7.157277686 | 232,736 | 0.029520116 |

The opcode proof reached **17,695,096,832 bytes peak process RSS** under a 32 GiB
cap; its 8 GiB attempt OOMed. The historical paired proof OOMed at 32 GiB after
896.773738901 s of process wall time. That failure is not a completed proving-time
denominator: **no full-proof speedup ratio is established**. Opcode auxiliary AES
rows are additional to the instruction counts above.

All use pinned leanVM `05d8a464`, the stable prover and one thread. The FAEST A/B
and new proof use local opcode patches; the historical paired proof is unpatched.
The controls use unpatched leanVM, different hash functions,
guests and padding, and bind `(pk, message)` without the concrete signature. XMSS
uses a benchmark pruned key. FAEST execution caps were 8 GiB/120 s; proof attempts
were 8 GiB/1,800 s then 32 GiB/3,600 s; controls used 32 GiB/900 s per case. This is
not a like-for-like security or signature-scheme comparison. Exact conditions,
raw records and CSVs: [execution A/B](experiments/aes128-instruction/full-exec/REPORT.md),
[complete proof](experiments/aes128-instruction/full-proof/REPORT.md),
[controls](experiments/single-signature-controls/REPORT.md).

## Reproduce

Fast archive checks require only Python 3.12+ and generate no proofs:

```sh
python3 -m unittest discover -s experiments -p 'test_*archive*.py'
```

Follow the [complete-proof commands](experiments/aes128-instruction/full-proof/COMMANDS.md)
to rebuild pinned dependencies, regenerate the public guest/witness, and verify the
343,440-byte proof. [Control proof verification](experiments/single-signature-controls/README.md)
is separate. New long measurements are explicitly opt-in and use fresh output directories.

## Limits and implementation

There is **no independent review, formal verification, or security-level claim**
for the combined system. Single samples do not establish timing distributions.
Complete recursive FAEST aggregation and upstream claim-type integration remain
unproven; the earlier partial BAVC proof is not complete signature coverage.

- [Opcode, constraints and tests](experiments/aes128-instruction/README.md);
  [paired guest and partial recursion](experiments/em128f/README.md).
- [Keccak-PRG variant](experiments/keccak-prg/README.md) is **not FAEST**. It replaces
  the AES PRG with one SHAKE128 permutation per call. Its complete verifier proves
  on unchanged leanVM in 3,649,281 steps. On one Apple M4 Max, proving took 6.2 s
  versus 44.7 s for the opcode guest. It has no security analysis.
- [Review status](docs/review-status.md), [historical design and remaining work](docs/design-review.md),
  [original spike](docs/genesis-spike.md), and [input provenance/licenses](experiments/em128f/THIRD_PARTY.md).
