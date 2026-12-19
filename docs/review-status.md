---
title: Review status and publication checks
last_updated: 2026-12-19
tags:
  - review
  - validation
  - measurements
---

# Review status and publication checks

**No independent review, formal verification or security-level approval is
claimed.** This is the single review-status record for the paired guest, opcode,
full execution, complete proof and signature-control publications. Historical
measurement reports and test evidence remain in their experiment directories.

## Required Pi panel

| Reviewer | Status | Reason |
| --- | --- | --- |
| bonsai2 | skipped | `implementation_done` is not exposed in this Codex session or installed as a shell command. |
| gemini-3.8-flash | skipped | Same unavailable entry point; no reviewer request or verdict exists. |

The local Pi extension declares these two reviewers, but is not registered here.
After the publication tests, command invocation also returned `command not found`
(exit 127). A second collection call cannot collect a panel that never started.
No panel run started and no settled report or findings exist to collect or dispose
of. The complete publication diff lacks panel coverage, as do the underlying guest,
21 VM patches, measurement harness and proof constraints. Author inspection and
passing tests are not panel approval. The repository rule permits a normal PR
when this gate is unavailable; it does not authorize a merge. GitHub check/review
status is reported separately with the delivered PR head.

## Complete-proof publication validation (2026-12-17)

- Archive checks: 13 passed, including exact CSV rederivation from retained raw
  records, preserved measured harness/proof hashes, corruption detection, resource
  limits, fresh-output guards and path/size exclusions. No coverage rate is claimed.
- AES package checks: 4 passed; guest tests: 5 passed; pinned ISA/core/verifier
  tests: 46 passed. Both single-block CLI variants proved and verified separately.
- Paired publication checks: 4 passed; native reference tests: 7 passed; budget
  admission checks: 8 passed. Shell syntax, Python syntax, Rustfmt, all three
  relevant Clippy commands with warnings denied, and workflow YAML checks passed.
- The saved complete proof verified with the rebuilt harness; the rebound
  signature binding was rejected. Both saved XMSS/SPHINCS proofs verified, and
  their changed-claim and changed-proof controls rejected. New verification times
  are validation only; archived measurement values were not replaced.
- A fresh copy containing only publishable files passed archive checks and
  regenerated all seven guest/input hashes without the original build caches.
  Changed-document relative links and edited YAML frontmatter were checked.

Author inspection found a malformed pre-existing YAML scalar in the edited design
record; it was corrected. There are no unresolved author findings or follow-up
issues. All final edits remain independently unreviewed because the panel is
unavailable; long full-signature measurements were not rerun.

## Keccak-PRG variant publication (2026-12-19)

`experiments/keccak-prg` is a non-FAEST variant. It has no panel coverage and no
independent review. Author checks:

- Archive checks: 13 passed.
- `test_keccak_prg.py`: both vectors accepted. Four regenerated signature mutations
  and three witness corruptions were rejected.
- The saved proof verified in a separate process and was rejected under another
  vector's binding.
- The variant and reference verifiers each rejected the other's signatures.
- The same-host opcode proof matched the archived proof hash.

No security level or coverage percentage is claimed.

## Scope of the retained historical validation

The opcode archive records package checks (4), guest tests (5), ISA/core/verifier
tests (46), adversarial committed-witness rejection, actual single-block stable
proofs, Rustfmt and Clippy. Manual inspection covered S-box zero handling, field
membership, rounds/key expansion, memory binding, dummy balance, padding and claim
bounds. The existing test-only GKR behavior is unchanged; production proving has
no new validation bypass. Recursive and experimental-prover opcode integration
and formal Lean proofs remain outside that prototype's tested scope.

The paired archive records native differential, adversarial guest, partial
recursive acceptance/rejection and resource-guard tests. Its publication evidence
is in `experiments/em128f/evidence/publication-validation.json`; coverage percentage
is unmeasured, and partial recursion does not prove complete signature coverage.

The execution/control publication recorded six archive checks, preparation matching
all seven guest/input hashes, paired publication checks (4), reference tests (7),
budget tests (8), and both saved control proofs accepted with changed-claim and
changed-proof negatives rejected. The measured A/B runner's formatting-only source
snapshot and original hashes remain. Its redundant implementation patch and former
publication note are available in Git at `c8983c6b`; delivered sources and relative
dependency layouts are the reproduction path. The original no-overwrite guards
remain, and no complete FAEST proof was generated during that earlier publication.

The later complete-proof archive records one 8 GiB OOM, one successful 32 GiB
proof, separate-process verification, and rejection of both the rebound proof
claim and regenerated mutated-signature guest at final Fiat–Shamir acceptance.
Original raw sample logs were checked before publication; their counts, observed
thread/swap maxima and hashes remain in the sampling summary. Neither original
long proof attempt was repeated for this publication.
