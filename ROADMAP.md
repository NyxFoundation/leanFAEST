# ROADMAP

Sketch only; every strategic step after the first is an owner decision pending.

1. **Spec v0 (this repo, now).** The seed is committed: scope + measured constraints + four
   open questions, nothing invented. Next: the owner walks the open questions (TODO-owner).
2. **Chunked-claim design review.** With (a)–(d) answered, write the actual chunking design:
   the chunk boundary, the chunk-image strategy, the odd-lane layout port, and the binding of
   the chunk chain to one claim — reviewable as a design doc against the measured per-chunk
   costs before any vm code moves.
3. **Guest prototype re-parent.** Re-parent the spike's ported pieces (the AES-PRG anchors,
   the SHAKE sponge, the VOLE/QuickSilver assembly) into this repo as the FAEST-EM-128f
   guest prototype, structured as the leaf-claim recipe chunks (the spike's guests stay as
   exec-mode repros).
4. **Upstream proposal draft.** Owner decision pending — if taken, prepare the
   leanEthereum-side proposal (the new claim type + the guest + the formal plan) and the
   faest-side contact notes; both remain drafting work until the owner approves the send.
