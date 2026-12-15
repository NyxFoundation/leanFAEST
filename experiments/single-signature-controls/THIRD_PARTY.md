# Source provenance and third-party notices

The owner authorized publication of this local experiment from the sibling
single-signature-controls workspace, based on leanFAEST `3791fd9`.
Original per-file identities are in `provenance.json`; published identities are
in `publication-sha256.json`. No new repository-wide license is selected.

The harness uses [leanEthereum/leanVM](https://github.com/leanEthereum/leanVM/tree/05d8a464e96ee79132fdfc3ca9323ea6b427f76f)
at exactly `05d8a464e96ee79132fdfc3ca9323ea6b427f76f`, under MIT OR Apache-2.0.
The existing [MIT](../em128f/licenses/leanvm-MIT.txt) and
[Apache-2.0](../em128f/licenses/leanvm-APACHE.txt) notices cover its code and
adaptations; the public clone retains both original files. The Rust runner and
Python measurement scripts are owner-authorized local experiment code.

Fixtures were checked byte-for-byte against the first public-key/signature record
of the original upstream-generated signer caches recorded in `provenance.json`.
Those caches are generated artifacts, not files claimed to exist in the pinned
Git revision. The fixture/message sizes match the pinned public deserializers,
and native verification and saved-proof verification independently accept them.
No secret key or key-generation seed is included. XMSS's benchmark pruned key
and the control claims' limitations remain explicit in the report.

Cargo.lock pins registry dependencies and checksums. Dependencies are not vendored;
their original upstream license grants continue to apply.
