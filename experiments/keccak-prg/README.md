# Keccak-PRG variant: FAEST-EM-128f with SHAKE128 seed expansion (not FAEST)

Can the verifier get lighter **without changing leanVM** by replacing FAEST's
AES-based seed expansion with the hash leanVM already proves (Keccak-f[1600],
the existing `KECCAK` table)? On one host, yes. The complete verifier, including
the final Fiat–Shamir check, produced a proof on unmodified leanVM `05d8a464`.

**This is a different signature scheme.** Standard FAEST signatures (the KAT) are
rejected by the variant, and variant signatures are rejected by faest-ref. Both
were checked natively. No security level is claimed.

## Same-host results (one signature, one sample each)

Measured 2026-12-19 on an Apple M4 Max (macOS 27.2.1, arm64): stable prover, one
thread, `log_inv_rate=1`, no memory cap. The earlier reports used a Ryzen, so
compare only rows from the same host. The opcode proof made here is byte-identical
to the published Ryzen proof (SHA-256 `d4234034…4a59`); the prover is deterministic.

| Guest | leanVM | VM cycles | Committed words | Proving, s | Peak RSS | Proof, bytes | Verify, ms |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| FAEST, paired-row AES (KAT) | unchanged | 44,310,496 | 889,192,448 | not attempted here; OOM at 32 GiB on Ryzen | — | — | — |
| FAEST, AES128_ENC opcode (KAT) | 21 patches | 15,237,764 | 394,264,576 | 44.661 | 16.82 GB | 343,440 | 25.6 |
| **Keccak-PRG variant** (fresh key) | **unchanged** | **3,649,281** | **79,691,776** | **6.209** | **5.72 GB** | **289,472** | **27.8** |

The variant needs 12.1× fewer cycles than the unchanged-VM AES guest. Against the
opcode guest on this host, it needs 4.2× fewer cycles and 4.9× fewer committed
words, proves 7.2× faster in 1/2.9 of the memory, and its proof is 16% smaller.

How each row was measured:

- **Paired-row AES row:** executed here with the em128f harness. Its guest hash
  matches the archived `649405…0ef4`.
- **Opcode row:** proved here with the aes128-instruction harness, after applying its
  21 checksummed patches. Its committed words come from the published deterministic layout.
- **Keccak-PRG row:** produced by `faest-run prove`.

Peak RSS is the child's `ru_maxrss`, and committed words are the lane-padded layout
size. Verification runs in a separate process.

Native faest-ref verification on this host: AES (ARMv8 crypto) 1.606 ms versus
Keccak (`opt64`) 3.008 ms, median of 7×200 verifications. Signing was not timed.

## Where the cycles went (per-function `DBG_PROF`)

| Part | Paired-row AES | Keccak-PRG |
| --- | ---: | ---: |
| BAVC tree expansion | 7,757,987 | 76,381 |
| BAVC leaf commitments | 8,188,416 | 101,376 |
| VOLE seed expansion | 24,325,632 | 534,528 |
| PRG bookkeeping (IV/tweak `add32` counters, opening seeds, raw-column ties) | 1,355,285 | 256,910 |
| Unchanged rest (VOLE linear stage, QuickSilver/EM, transcript, `main`) | 2,683,176 | 2,680,086 |

The rest is now 73% of the total: `field_encode`, `unpack_bits` and `crt_row`
dominate. Profiles: [AES](evidence/profile-aes-paired.txt), [Keccak](evidence/profile-keccak.txt).

## Variant definition

`PRG(key, iv, tweak, n) = SHAKE128(key || iv || le32(tweak))[0:n]` replaces faest-ref's
`prg`, `prg_2_lambda` and `prg_4_lambda` ([patch](faest-keccak-prg.patch)). It is used
for the tree, EM leaf commitments, VOLE expansion and the signer's `u_hi` mask, with
FAEST v3's tweaks. The input is 36 bytes and every output (32 or 90 bytes) fits one
168-byte block, so each call is one permutation. Parameters, OWF, transcript hashes
and the 4,170-byte layout are unchanged.

The guest ([keccak_prg.py](keccak_prg.py)) keeps seeds and PRG outputs in 16-byte cells,
which is the `KECCAK` row's own layout. This avoids the per-block bit decomposition that
remains in the opcode guest (≈430 cycles per 128-bit output). Each PRG call is one
`KECCAK` row: about 2,190 tree nodes (the exact count depends on the challenge), 2,304
commitments and 2,304 VOLE leaves, giving 7,607 rows for `keccak-a` including the transcript.
VOLE columns accumulate as cells and are tied once to the pinned advice bytes (120
columns), which `vole_linear` range-checks. Everything after that is the measured
em128f "fixed" guest, unchanged, except that the unused prepared AES IV is not
emitted.

## Checks

[test_keccak_prg.py](test_keccak_prg.py) executes the guest; it never proves.

- **Accepted:** two independently keyed vectors, both on the same guest source.
- **Rejected at `chall_3`:** signature bit flips at 100 (VOLE correction), 1814
  (QuickSilver), 2000 (declared commitment) and 2600 (opening seed), each with all
  advice recomputed.
- **Rejected by the new raw-column constraint:** corrupted `qraw` advice bytes 3 and 89.
- **Rejected at the signature binding:** a corrupted signature witness byte.

The saved proof verifies in a separate process
([record](evidence/check-keccak-a.stdout)). It is rejected under another vector's
public binding.

## Reproduce

You need Python 3.12+ with `cryptography==49.0.0`, Meson, Ninja, a C compiler and
the pinned nightly. Put the pinned leanVM and faest-ref sources in `../em128f/.deps/`
(see the em128f README). These steps were run on macOS arm64 only.

```sh
cd ../em128f
cargo build --release --locked --bin faest-run --bin field-map
./target/release/field-map | python3 -c 'import json,sys; print(json.dumps(json.load(sys.stdin), indent=2))' > out/field-map.json
cp -R .deps/faest vendor/faest && cp -R .deps/faest vendor/faest-keccak
patch -p1 -d vendor/faest-keccak < ../keccak-prg/faest-keccak-prg.patch
for b in ref:faest keccak:faest-keccak; do
  meson setup build/${b%%:*} vendor/${b#*:} --buildtype=release -Dbenchmarks=disabled -Ddocs=disabled -DSHA3=opt64
  ninja -C build/${b%%:*}
done
cc -O3 -std=c11 -Ibuild/keccak -Ivendor/faest-keccak native/control.c -Lbuild/keccak -lfaest \
  -Wl,-rpath,$PWD/build/keccak -o build/keccak-control
build/keccak-control verify ../keccak-prg/inputs/keccak-a
cd ../keccak-prg && python3 test_keccak_prg.py
../em128f/target/release/faest-run prove ../em128f/guest/keccak-a.py ../em128f/inputs/keccak-a.json out.proof
```

`inputs/` holds the two public vectors used here. They are fresh random keys
(`build/keccak-control generate PREFIX`), not KATs, and no secret keys are kept.

## Files

- **Native patch:** `faest-keccak-prg.patch`, applied to faest-ref `aes.c`.
- **Guest helpers:** `keccak_prg.py` (zkDSL).
- **Guest and witness generator:** `keccak_guest.py`. It reuses the em128f
  generators and swaps only the PRG and the BAVC/VOLE emitters.
- **Execution checks:** `test_keccak_prg.py`.
- **Inputs:** `inputs/keccak-{a,b}.{pk,message,sig}.bin`, public only.
- **Evidence:** `evidence/`. It holds the Keccak proof and its prove and check records,
  both per-function profiles, native verify CSVs, and the same-host opcode proof's
  stdout and phase trace. The opcode proof itself is identical to
  `../aes128-instruction/full-proof/evidence/prove-32g.proof`, so it is not duplicated.

Provenance: the patch modifies faest-ref
[`d2f15dd`](https://github.com/faest-sign/faest-ref/tree/d2f15dd7ff570ec00adb5bf0ceec4296a7d2109f)
(MIT, see `../em128f/licenses/faest-MIT.txt`). leanVM
[`05d8a464`](https://github.com/leanEthereum/leanVM/tree/05d8a464e96ee79132fdfc3ca9323ea6b427f76f)
is used unchanged. The guest helpers adapt this repository's em128f DSL.

## Limits

These are single samples on one laptop, without cgroup caps. There is no independent
review and no security analysis. FAEST's v3 security argument does not automatically
carry over to the SHAKE128 PRG, even with the same IV and tweak domain separation.
Native signing cost and other parameter sets were not measured.
