# Measurement publication checks

Prepared on 2026-12-15 from master merge `305cb326cccbfabf9cbe56155031f9dd7ae05e72`.
The complete execution A/B and XMSS/SPHINCS measurement values remain historical.
No complete FAEST proof or new signature-control proof was generated for publication.

## Local validation

- Six archive checks: published hashes and size/path exclusions, original inputs
  and runner identities, CSV/raw-record agreement, A/B arithmetic, control
  proof sizes/outcomes and serial execution, and refusal to overwrite evidence.
- AES package checks (4), guest tests (5), pinned ISA/core/verifier tests (46),
  Rust formatting and both project/core Clippy commands with warnings denied.
- Existing EM-128f publication checks (4), reference checks (7) and budget
  admission checks (8), plus shell syntax checks.
- The historical implementation patch applies to a clean master archive.
  Fresh preparation recreates all seven generated guest/input hashes and both
  public bindings. Full executions were not rerun.
- The public control runner builds from the relative dependency layout with the
  unchanged Cargo.lock. Both saved proofs verify with changed-claim and
  changed-proof negatives rejected; these checks do not generate proofs.
- Original control files match their recorded hashes; public fixtures match
  their original signer-cache records; FAEST support sources match pinned Git
  blobs. Existing upstream MIT/Apache notices remain linked and applicable.

Publication fixed nested Cargo workspace resolution and made both command-line
measurement entry points reject existing archives before any measurement starts.
The full A/B `implementation.patch` is the historical source patch on `98e7d6d`;
the delivered `run.py` additionally requires an explicit empty evidence directory.
The supplied Rust sources preserve the measured behavior; no new timing claim is
made from the publication checks.

## Review gate

| Reviewer | Status | Reason |
| --- | --- | --- |
| Pi panel (all reviewers) | Not started; unavailable | No `implementation_done` tool is exposed; command discovery returned `command not found` (exit 127). No reviewer roster or individual verdicts could be obtained. |

The gate was attempted after local checks and before commit/push. No panel run
exists to collect, and there are no panel findings to accept or decline. The
entire publication diff, including documentation, path changes, runner guards,
CI checks and final hash manifests, remains without independent panel review.
Manual inspection and passing tests do not imply panel approval. This limitation
does not block a normal PR under the repository's review rule. PR checks and any
subsequent GitHub reviews are reported separately at delivery; no merge is authorized.
