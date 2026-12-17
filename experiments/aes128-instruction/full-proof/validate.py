"""Validate the published archive without build artifacts, writes, execution or proving."""
import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
EVIDENCE = ROOT / "evidence"
STAGES = {"inspect-paired", "inspect-opcode", "prove-8g", "prove-32g",
          "check", "reject-proof", "reject-exec"}


def check_hashes(root, manifest):
    for relative, expected in manifest.items():
        path = root / relative
        assert path.resolve().is_relative_to(root.resolve()), relative
        assert hashlib.sha256(path.read_bytes()).hexdigest() == expected, relative


def check_identity():
    manifest = json.loads((ROOT / "publication-sha256.json").read_text())
    check_hashes(ROOT, manifest)
    original = json.loads((ROOT / "original-artifact-sha256.json").read_text())
    publication = json.loads((ROOT / "publication.json").read_text())
    check_hashes(ROOT, {name: original[name] for name in publication["unchanged_measured_artifacts"]})
    identity = load("identity.json")
    preserved = {name: sha for name, sha in identity["sha256"].items()
                 if name.startswith("em128f/inputs/") or name.endswith("patches/manifest.json")
                 or "/full-proof/harness/" in name or name.endswith("full-proof/PLAN.md")}
    check_hashes(ROOT.parents[1], preserved)
    preparation = json.loads((ROOT.parent / "full-exec/preparation.json").read_text())
    assert identity["preparation"] == preparation
    assert identity["repository_head"] == publication["measurement_base"]


def load(name):
    return json.loads((EVIDENCE / name).read_text())


def records(name):
    return [json.loads(line) for line in (EVIDENCE / name).read_text().splitlines()]


def check_shapes():
    for stage, cycles, aes in [("inspect-paired", 44310496, 0), ("inspect-opcode", 15237764, 22802)]:
        setup, shape = records(f"{stage}.stdout")
        assert setup["public_binding"] == "fb0e121a0ca310ff3254935ec514098df1dc10d6e830dcfbad700549e878f825"
        assert shape["cycles"] == cycles == sum(shape["rows"][:7])
        assert shape["rows"][6:] == [aes, aes * 10, aes * 6]
        assert shape["unconstrained_reads"] == 0 and shape["public_cells_match"] and shape["guest_returned"]
        assert sum(stream["field_words"] for stream in setup["witness_streams"]) == 15443
        for table in shape["tables"]:
            assert table["padded_rows"] >= table["executed_rows"]
            assert table["padded_rows"].bit_count() == 1
        assert shape["committed_field_words"] >= shape["placed_field_words"]
        assert shape["committed_field_words"] <= shape["announced_stack_words"]
        assert shape["committed_field_words"] == shape["commitment_lanes"] << (shape["log_ntt_domain"] - 1)


def check_resources():
    proof_total = 0
    samples = load("sample-summary.json")
    assert set(samples) == STAGES
    assert {p.name.removesuffix(".resources.json") for p in EVIDENCE.glob("*.resources.json")} == STAGES
    original = json.loads((ROOT / "original-artifact-sha256.json").read_text())
    for path in EVIDENCE.glob("*.resources.json"):
        result = json.loads(path.read_text())
        assert result["status"] == "completed", path.name
        expected = (32 if result["stage"] == "prove-32g" else 8) << 30
        group = result["final_cgroup"]
        assert int(group["memory.max"]) == expected
        assert int(group["memory.swap.max"]) == group["memory.swap.peak"] == 0
        assert result["oom_kill"] == group["memory.events"]["oom_kill"]
        assert result["elapsed_ns"] <= (result["wall_limit_seconds"] + 10) * 1_000_000_000
        stage = result["stage"]
        sample = samples[stage]
        assert sample["sample_count"] > 0
        assert sample["max_observed_child_threads"] == 1
        assert sample["max_observed_process_swap_bytes"] == sample["max_observed_cgroup_swap_bytes"] == 0
        assert sample["source_sha256"] == original[f"evidence/{stage}.samples.jsonl"]
        assert result["exit_code"] == (-9 if stage == "prove-8g" else 0)
        assert result["oom_kill"] == (1 if stage == "prove-8g" else 0)
        assert not result["timed_out"]
        if result["stage"].startswith("prove-"):
            proof_total += result["elapsed_ns"]
    assert proof_total < 5400 * 1_000_000_000
    return proof_total


def check_proof_and_controls():
    proof = records("prove-32g.stdout")[-1]
    shape = records("inspect-opcode.stdout")[-1]
    assert proof["kind"] == "proof"
    assert proof["rows"] == shape["rows"] and proof["cycles"] == shape["cycles"]
    assert proof["total_committed"] == shape["placed_field_words"]
    assert proof["proof_bytes"] == (EVIDENCE / "prove-32g.proof").stat().st_size
    assert records("check.stdout")[-1]["accepted"] is True
    assert records("reject-proof.stdout")[-1]["accepted"] is False
    rejected = records("reject-exec.stdout")[-1]
    assert rejected["accepted"] is False and rejected["site"] == "main (line 975)"
    bindings = load("identity.json")["preparation"]["bindings"]
    for stage in ("prove-32g", "check", "reject-proof", "reject-exec"):
        setup = records(f"{stage}.stdout")[0]
        assert setup["public_binding"] == bindings["rebound" if stage.startswith("reject-") else "original"]
        assert setup["threads"] == 1 and setup["log_inv_rate"] == 1
        assert setup["prover"] == "stable" and setup["low_memory"] is False


def check_prepared():
    """Check explicitly regenerated guests and witnesses against the recorded identities."""
    check_hashes(ROOT.parent / "full-exec/generated", load("identity.json")["preparation"]["sha256"])
    source = (ROOT.parent / "full-exec/generated/opcode.py").read_text().splitlines()
    assert source[974].strip() == "assert chall_3_computed[byte] == signature[4134 + byte]"
    original = json.loads((ROOT.parent / "full-exec/generated/original.json").read_text())
    rebound = json.loads((ROOT.parent / "full-exec/generated/rebound.json").read_text())
    sig = original["witness"]["signature"][0]
    changed = rebound["witness"]["signature"][0]
    assert [i for i, pair in enumerate(zip(sig, changed)) if pair[0] != pair[1]] == [1814]
    assert int(sig[1814]) ^ int(changed[1814]) == 1


def main():
    check_identity()
    check_shapes()
    proof_total = check_resources()
    check_proof_and_controls()
    result = {"result": "passed", "scope": "archived evidence consistency; no new execution or verification",
              "proving_attempt_wall_ns": proof_total,
              "checks": ["pinned artifacts and guest hashes", "full execution counts and AES auxiliary rows",
                         "complete guest return and public binding", "zero unconstrained reads",
                         "layout consistency", "explicit cgroup caps", "zero swap", "one observed child thread",
                         "wall deadlines and cumulative budget", "proof rows match measured full guest",
                         "separate-process verification", "mutated-signature proof binding rejection",
                         "mutated-signature rejection at final Fiat-Shamir predicate"]}
    print(json.dumps(result))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prepared", action="store_true",
                        help="also check regenerated full-exec/generated guest and witness files")
    if parser.parse_args().prepared:
        check_prepared()
    main()
