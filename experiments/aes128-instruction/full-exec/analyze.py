"""Validate completed A/B records and export exact execution-only measurements."""
import argparse
import collections
import csv
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent


def read_run(evidence, variant, case):
    label = f"full-ab-{variant}-{case}"
    setup, execution = [json.loads(line) for line in (evidence / f"{label}.stdout").read_text().splitlines()]
    resource = json.loads((evidence / f"{label}.resources.json").read_text())
    assert resource["status"] == "completed" and resource["exit_code"] == 0
    assert resource["cgroup_memory_max"] == "8589934592"
    assert resource["cgroup_swap_max"] == "0" and resource["cgroup_swap_peak_bytes"] == 0
    assert setup["threads"] == 1 and setup["low_memory"] is False
    assert execution["accepted"] == (case == "original")
    assert execution["guest_returned"] == (case == "original")
    if case != "original":
        assert execution["fault"].startswith("Conflict ")
        source = ROOT / "generated" / ("original.py" if variant == "paired" else "opcode.py")
        line = int(re.search(r"line (\d+)", execution["site"])[1])
        statement = source.read_text().splitlines()[line - 1].strip()
        target = "assert chall_3_computed[byte] == signature[4134 + byte]"
        if case.startswith("wrong-public"):
            target = "public[1] =" if case.endswith("0") else "public[GEN] ="
        assert statement.startswith(target), (case, statement)
        execution["rejection_statement"] = statement
    return {"variant": variant, "case": case, "setup": setup,
            "execution": execution, "resource": resource}


def profile(evidence, variant):
    lines = (evidence / f"full-ab-{variant}-original.profile").read_text().splitlines()
    counts = {int(a): int(b) for line in lines if line[0].isdigit() for a, b in [line.split()]}
    functions = [line.split()[1:] for line in lines if line.startswith("F ")]
    totals = {name: sum(counts.get(pc, 0) for pc in range(int(start), int(start) + int(size)))
              for name, start, size in functions}
    return counts, totals


def compare(evidence, runs):
    paired, opcode = (next(run for run in runs if run["variant"] == variant and run["case"] == "original")
                      for variant in ("paired", "opcode"))
    baseline, changed = paired["execution"]["cycles"], opcode["execution"]["cycles"]
    assert baseline == 44_310_496
    assert paired["execution"]["dynamic_aes128_enc"] == 0
    for run in (paired, opcode):
        assert run["execution"]["unconstrained_reads"] == 0
        assert run["execution"]["public_cells_match"]
    _, base_functions = profile(evidence, "paired")
    counts, op_functions = profile(evidence, "opcode")
    differences = {name: {"paired": base_functions.get(name, 0), "opcode": op_functions.get(name, 0)}
                   for name in base_functions.keys() | op_functions.keys()
                   if base_functions.get(name, 0) != op_functions.get(name, 0)}
    assert set(differences) == {"expand_node", "commitment_leaf", "vole_leaf"}
    assert sum(v["paired"] - v["opcode"] for v in differences.values()) == baseline - changed
    aes = collections.Counter()
    for site in opcode["setup"]["aes_sites"]:
        aes[site["site"].split()[0]] += counts[site["pc"]]
    assert dict(aes) == {"expand_node": 4370, "commitment_leaf": 4608, "vole_leaf": 13824}
    assert sum(aes.values()) == opcode["execution"]["dynamic_aes128_enc"] == 22802
    return {"baseline_cycles": baseline, "opcode_cycles": changed, "delta_cycles": changed - baseline,
            "reduction_percent": 100 * (baseline - changed) / baseline,
            "opcode_over_baseline": changed / baseline, "baseline_over_opcode": baseline / changed,
            "historical_cycles_difference": baseline - 44_310_496,
            "dynamic_aes_by_site": dict(aes), "changed_function_cycles": differences,
            "unchanged_function_cycles": baseline - sum(v["paired"] for v in differences.values())}


def export(evidence, runs, comparison):
    rows = []
    for run in runs:
        execution, resource = run["execution"], run["resource"]
        rows.append({"scope": "full_faest_em128f_v3_execution_only", "variant": run["variant"],
                     "case": run["case"], "accepted": execution["accepted"],
                     "guest_returned": execution["guest_returned"],
                     "cycles": execution.get("cycles", "unmeasured_rejected_run"),
                     "dynamic_aes128_enc": execution.get("dynamic_aes128_enc", "unmeasured_rejected_run"),
                     "execution_ns": execution["execution_ns"], "compile_ns": run["setup"]["compile_ns"],
                     "wall_ns": resource["elapsed_ns"],
                     "peak_process_rss_bytes": resource["kernel_peak_process_rss_bytes"],
                     "cgroup_peak_bytes": resource["cgroup_peak_bytes"],
                     "memory_limit_bytes": resource["cgroup_memory_max"], "time_limit_seconds": 120,
                     "threads": 1, "proof": "not_run"})
    with (evidence / "results.csv").open("w") as output:
        writer = csv.DictWriter(output, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    scalar_comparison = {key: value for key, value in comparison.items() if not isinstance(value, dict)}
    with (evidence / "comparison.csv").open("w") as output:
        writer = csv.DictWriter(output, fieldnames=list(scalar_comparison))
        writer.writeheader()
        writer.writerow(scalar_comparison)
    result = {"scope": "execution_only_no_proof", "positive_runs_per_variant": 1,
              "comparison": comparison, "runs": runs}
    (evidence / "summary.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(comparison, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", type=Path, default=ROOT / "evidence")
    evidence = parser.parse_args().evidence.resolve()
    runs = [read_run(evidence, variant, case)
            for case in ("original", "rebound", "wrong-public-0", "wrong-public-1")
            for variant in ("paired", "opcode")]
    export(evidence, runs, compare(evidence, runs))


if __name__ == "__main__":
    main()
