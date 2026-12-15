# Third-party sources

The local patches modify [leanEthereum/leanVM](https://github.com/leanEthereum/leanVM)
at revision `05d8a464e96ee79132fdfc3ca9323ea6b427f76f`, distributed under
`MIT OR Apache-2.0`. The original MIT notice is reproduced in
[LICENSE-leanVM-MIT](LICENSE-leanVM-MIT). Bootstrap retains both original license
files in the archived dependency. Patch files identify every modified source.

The executor and algebraic differential tests use [RustCrypto AES 0.8.4](https://crates.io/crates/aes/0.8.4),
also `MIT OR Apache-2.0`; Cargo.lock pins its registry checksum and dependencies.
The algebraic AES relation is implemented here using
[FIPS 197](https://nvlpubs.nist.gov/nistpubs/FIPS/NIST.FIPS.197-upd1.pdf).

The paired-row baseline and resource monitor are imported from the existing
leanFAEST `experiments/em128f` source. Its provenance and notices remain in
[the existing notice file](../em128f/THIRD_PARTY.md). Python cryptography is used
by that existing preparation module; its pinned version is in requirements.txt.
