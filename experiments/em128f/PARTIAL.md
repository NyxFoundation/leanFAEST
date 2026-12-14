# Optional regeneration of the conditional partial proof

This is an explicit proving workload, not part of `reproduce.sh` or publication
validation. Complete `setup` and `prepare` in a fresh copy first, then deliberately run:

```sh
sh commands-partial.sh --prove-partial
```

The guard persists its ledger in `out/boundary-budget.json`: at most 12 proof calls
including failures and 3,600 seconds cumulative measured wall, 8 GiB / 900 seconds /
swap 0 per process including descendants, serial, one thread. The original experiment's
unused budget is not authorization for another run. Existing ledgers are refused.

The script makes four leaves, two first-level nodes, a second-level root, and two
diagnostic leaves (nine proof calls), then executes the 25-case recursive suite.
Diagnostic children are valid conditional transitions, not valid modified signatures.
Mixed inputs, incompatible boundaries, missing/reordered chunks, false completion,
corrupt child streams and full-signature acceptance are tested inside their respective
guest/verifier paths. The original full verifier must reject the partial VM proof.

This regenerates the relation, not necessarily identical proof bytes. The optional
fresh-copy wrapper was not executed for publication. The historical original runs
and short archived-fixture checks remain separate evidence. The final root alone
supports `sh reproduce.sh verify-partial`; intermediate proofs required for the
25-case suite are deliberately excluded from the snapshot.
