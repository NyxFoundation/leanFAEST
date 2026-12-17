# Bounded full-signature proving measurement

Approved scope: the complete AES128_ENC FAEST-EM-128f v3 KAT guest, including Fiat-Shamir rejection and both public binding cells. Original host adust; leanfaest master c8983c6b; pinned leanVM 05d8a464e96ee79132fdfc3ca9323ea6b427f76f plus the unchanged 21 archived patches. No upstream modification or publication.

1. Inspect execution rows and the public commitment layout for both existing guests, serially, each under 8 GiB / 180 seconds. Report exact logical sizes and allocation projections separately from measured peak memory.
2. Attempt the complete opcode proof once with 8 GiB memory.max, memory.swap.max=0, and a 1,800-second process wall deadline.
3. Only if rung 2 provides an attributable stop (phase plus resource evidence), attempt the same proof once with 32 GiB and a 3,600-second process wall deadline. Do not escalate after success or a semantic failure.

The cumulative proving deadline is 5,400 seconds (90 minutes), below the owner's two-hour maximum. The monitor kills the child at its deadline; systemd RuntimeMaxSec is deadline + 10 seconds as a cleanup backstop. The backstops total less than two hours too. Each proof starts a fresh process, compiles once and calls cpu::prove once, with stable prover, one thread, low_memory=false, log_inv_rate=1 and no swap. No statement, constraint, advice format, or proof-system parameter changes. Existing checked guest witness streams are retained without introducing host advice. No alternative retries.

Record nested monotonic tracing spans, command wall time, kernel wait4 peak RSS, cgroup peak, swap peak, memory.events (including oom_kill), exit signal, and last active phase. A completed proof must be written before a separate verification process checks it against the pinned original public binding. If successful, also check rejection with the recomputed mutated-signature binding and execute the existing rebound mutation guest input. Failure remains an unproven full signature; reduced statements are outside this measurement.

Historical comparator: the recorded paired baseline's 896.774 seconds / 32 GiB failure during Bus leaves. This is an archived comparison, not a new baseline proof attempt.
