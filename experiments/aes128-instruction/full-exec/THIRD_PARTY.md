# Full-execution archive provenance

This owner-authorized local experiment was measured on leanFAEST `98e7d6d` and
is published on master after its PR #3 merge `305cb32`. No measurement was rerun
for publication. The pinned leanVM revision and 21 opcode patches remain those
of the [parent experiment](../THIRD_PARTY.md).

`support/vendor/faest/{faest_aes.c.in,fields_constants.c}` were compared
byte-for-byte with [faest-ref](https://github.com/faest-sign/faest-ref/tree/d2f15dd7ff570ec00adb5bf0ceec4296a7d2109f)
at `d2f15dd7ff570ec00adb5bf0ceec4296a7d2109f`. Its
[MIT notice](../../em128f/licenses/faest-MIT.txt) applies, including to the
reference-generated `support/build/ref/tables_128f.h`. `support/out/field-map.json`
is the existing experiment's field isomorphism. `support-sha256.json` pins all four
public support files. The redundant implementation patch was removed during
consolidation; its original hash is retained and its bytes remain in Git history
at leanFAEST `c8983c6b`. The same notices apply to those historical copies. This is not a new blanket license grant.

`original-artifact-sha256.json` preserves the original archive's hash record,
including omitted generated guests and 10.9/11.1 MB per-PC profiles. Those profiles
were re-analyzed before publication; `evidence/summary.json` retains their
aggregate attribution, not the raw trace. `artifact-sha256.json` hashes delivered
files after path normalization. Original files remain local.

`${AES_EXPERIMENT}` in historical logs/command arrays means the parent directory;
`${PATH}` means the original environment path, redacted for portability. These
arrays are provenance, not executable shell commands. Use `reproduce.sh` for
portable reproduction. Measured numbers and acceptance outcomes are unchanged.
Generated sources/witnesses, compiled binaries, raw profiles and caches are
excluded; `prepare` regenerates the public inputs and verifies their recorded
source hashes. No secret keys or signing seeds are published.
