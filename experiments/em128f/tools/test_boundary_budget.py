"""Check that both authorization ceilings prevent further measured commands."""
from boundary_budget import limits, MAX_NS


def rejects(ledger, command):
    try:
        limits(ledger, command)
    except RuntimeError:
        return
    raise AssertionError("exhausted or active budget was accepted")


def main():
    proof = ["target/release/boundary-run", "leaf-prove", "input", "output"]
    assert limits({"runs": []}, proof) == (True, 900)
    rejects({"runs": []}, ["target/release/faest-run", "prove", "guest", "input", "output"])
    rejects({"runs": []}, ["target/release/tile-run", "leaf-prove", "input", "output"])
    rows = [{"status": "settled", "proof_attempt": True, "outer_elapsed_ns": 1} for _ in range(12)]
    rejects({"runs": rows}, proof)
    rejects({"runs": rows}, ["true"])
    rejects({"runs": [{"status": "settled", "proof_attempt": False, "outer_elapsed_ns": MAX_NS}]}, proof)
    rejects({"runs": [{"status": "running"}]}, proof)
    assert limits({"runs": [{"status": "settled", "proof_attempt": False,
                             "outer_elapsed_ns": MAX_NS-100*10**9}]}, proof) == (True, 98)
    print("8 budget admission checks passed")


if __name__ == "__main__":
    main()
