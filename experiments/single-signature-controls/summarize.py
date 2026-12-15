"""Validate completed records and emit the small result CSV and artifact hashes."""
import csv
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def read_json(path):
    return json.loads(path.read_text())


def records(scheme, mode):
    return {row["kind"]: row for row in
            map(json.loads, (ROOT / scheme / f"{mode}.stdout").read_text().splitlines())}


def row_for(scheme):
    prove, check = records(scheme, "prove"), records(scheme, "check")
    pr = read_json(ROOT / scheme / "prove.resources.json")
    vr = read_json(ROOT / scheme / "check.resources.json")
    before = read_json(ROOT / scheme / "case.preflight.json")
    execution, core = prove["execution"], prove["core_proof"]
    saved, checked = prove["saved_proof"], check["saved_proof_verification"]
    assert saved["proof_calls"] == 1 and saved["warmup_proofs"] == 0
    assert saved["xmss_claims"] + saved["sphincs_claims"] == 1
    assert checked["accepted"] and checked["changed_claim_rejected"] and checked["changed_proof_rejected"]
    assert execution["cycles"] == core["cycles"] == saved["cycles"]
    assert execution["unconstrained_reads"] == 0
    for result in (pr, vr):
        assert result["exit_code"] == 0 and result["max_observed_threads"] == 1
        assert result["cgroup"]["memory.max"] == str(32*1024**3)
        assert result["cgroup"]["memory.swap.peak"] == "0"
        assert "oom_kill 0\n" in result["cgroup"]["memory.events"]
    assert before["host_available_bytes"] >= 40*1024**3
    proof = (ROOT / scheme / "proof.bin").read_bytes()
    assert len(proof) == saved["proof_bytes"] == checked["proof_bytes"]
    return {"scheme": "leanXMSS" if scheme == "xmss" else "leanSPHINCS", "signatures": 1,
            "vm_steps": execution["cycles"], "execution_ns": execution["execution_ns"],
            "proving_wall_ns": core["proving_ns"], "verification_ns": checked["verification_ns"],
            "proof_bytes": len(proof), "core_proof_bytes": core["core_proof_bytes"],
            "proving_process_peak_rss_bytes": pr["kernel_peak_rss_bytes"],
            "proving_process_sampled_hwm_bytes": pr["sampled_hwm_bytes"],
            "verification_process_peak_rss_bytes": vr["kernel_peak_rss_bytes"],
            "case_cgroup_peak_bytes": int(vr["cgroup"]["memory.peak"]),
            "case_swap_peak_bytes": int(vr["cgroup"]["memory.swap.peak"]),
            "start_available_bytes": before["host_available_bytes"],
            "minimum_available_bytes": min(pr["minimum_available_bytes"], vr["minimum_available_bytes"]),
            "proof_process_wall_ns": pr["wall_ns"], "check_process_wall_ns": vr["wall_ns"],
            "compile_before_proof_ns": prove["setup"]["guest_compile_ns"],
            "compile_before_check_ns": check["setup"]["guest_compile_ns"],
            "aggregate_with_separate_execution_ns": saved["aggregate_with_standalone_execution_ns"],
            "verdict": "accepted", "changed_claim": "rejected", "changed_proof": "rejected",
            "threads": 1, "log_inv_rate": 1, "log_committed": execution["log_committed"],
            "committed_words_before_final_power_two_pad": execution["committed_words"],
            "unified_guest_instructions": execution["bytecode_instructions"],
            "padded_bytecode_rows": execution["padded_bytecode_rows"],
            "proof_sha256": hashlib.sha256(proof).hexdigest()}


def main():
    rows = [row_for(scheme) for scheme in ("xmss", "sphincs")]
    end_xmss = read_json(ROOT / "xmss/check.resources.json")
    start_sphincs = read_json(ROOT / "sphincs/case.preflight.json")
    assert end_xmss["started_monotonic_ns"] + end_xmss["wall_ns"] < start_sphincs["monotonic_ns"]
    with (ROOT / "results.csv").open("w") as output:
        writer = csv.DictWriter(output, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    (ROOT / "results.json").write_text(json.dumps(rows, indent=2) + "\n")
    print(json.dumps(rows, indent=2))


if __name__ == "__main__":
    main()
