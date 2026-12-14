"""Exercise actual phase-boundary and second-level recursive acceptance/rejection."""
import json

from test_tiles import ROOT, BINDING, changed_binding, run

RUNNER = str(ROOT / "target/release/boundary-run")


def node(name, left, right, accept=False):
    return run(name, [RUNNER, "node-exec", f"out/{left}.proof", f"out/{right}.proof", f"out/{name}"],
               accept, not accept)


def check(name, binding=BINDING, start=34, end=38, accept=False, proof="out/boundary-level2.proof"):
    return run(name, [RUNNER, "check", proof, binding, str(start), str(end)], accept)


def package(name, artifact, edit):
    data = json.loads((ROOT / f"out/{artifact}.witness.json").read_text())
    edit(data)
    path = ROOT / f"inputs/{name}.json"
    path.write_text(json.dumps(data)+"\n")
    return run(name, [RUNNER, "witness-exec", str(path)], False, True)


def leaf(name, edit):
    data = json.loads((ROOT / "inputs/boundary-36.json").read_text())
    edit(data)
    path = ROOT / f"inputs/{name}.json"
    path.write_text(json.dumps(data)+"\n")
    return run(name, [RUNNER, "leaf-exec", str(path), f"out/{name}"], False, True)


def corrupt_scalar(data):
    stream = data["witness"]["stream"][0]
    stream[0] = str(int(stream[0]) ^ 1)


def nonzero_initial_commitment(data):
    data["witness"]["state_in"][0][-1] = "1"
    data["expected_after"][-1] = "1"


def wrong_output(data):
    data["expected_after"][4607] = str(int(data["expected_after"][4607]) ^ 1)


def corrupt_root():
    proof = bytearray((ROOT / "out/boundary-level2.proof").read_bytes())
    proof[-1] ^= 1
    (ROOT / "out/boundary-corrupt.proof").write_bytes(proof)
    return check("boundary-test-corrupt-root", proof="out/boundary-corrupt.proof")


def main():
    results = [check("boundary-test-final", accept=True),
               node("boundary-test-level2-exec", "boundary-left", "boundary-right", True),
               node("boundary-test-phase-crossing", "boundary-35", "boundary-36", True),
               node("boundary-test-level2-crossing", "boundary-left", "boundary-36", True),
               node("boundary-test-level2-mixed-input", "boundary-left", "boundary-mixed-36"),
               node("boundary-test-level2-forged-boundary", "boundary-left", "boundary-forged-36"),
               node("boundary-test-level2-missing-range", "boundary-left", "boundary-37"),
               node("boundary-test-reordered-level1", "boundary-right", "boundary-left"),
               node("boundary-test-mixed-input", "boundary-35", "boundary-mixed-36"),
               node("boundary-test-forged-boundary", "boundary-35", "boundary-forged-36"),
               node("boundary-test-missing-range", "boundary-34", "boundary-36"),
               node("boundary-test-duplicated-range", "boundary-35", "boundary-35")]
    results.append(package("boundary-test-missing-child", "boundary-level2", lambda p: p["witness"]["stream"].pop()))
    results.append(package("boundary-test-invalid-child", "boundary-level2", corrupt_scalar))
    results.append(package("boundary-test-fake-count", "boundary-level2",
                           lambda p: p["witness"]["tile_header"][0].__setitem__(3, "1")))
    results.append(package("boundary-test-fake-completion", "boundary-level2",
                           lambda p: p["witness"]["tile_header"][0].__setitem__(10, "1")))
    results.append(package("boundary-test-wrong-phase", "boundary-36", lambda p: p["witness"]["phase_mode"][0].__setitem__(0, "0")))
    results.append(leaf("boundary-test-output-change", wrong_output))
    results.append(leaf("boundary-test-uncleared-commitments", nonzero_initial_commitment))
    for part, name in enumerate(("pk", "message", "signature")):
        results.append(check(f"boundary-test-wrong-{name}", changed_binding(part)))
    results.append(check("boundary-test-incomplete-range", start=0, end=72))
    results.append(corrupt_root())
    results.append(run("boundary-test-original-full-verifier", [str(ROOT / "target/release/faest-run"), "check",
                       "guest/full-fixed-kat.py", "inputs/full-fixed-kat.json", "out/boundary-level2.vmproof"], False))
    expected = json.loads((ROOT / "out/boundary-level2.witness.json").read_text())
    actual = json.loads((ROOT / "out/boundary-test-level2-exec.witness.json").read_text())
    assert expected == actual, "honest recursive witness changed"
    (ROOT / "out/boundary-tests.json").write_text(json.dumps(results, indent=2)+"\n")
    print(json.dumps({"passed": len(results), "full_signature": False,
                      "scope": "phase boundary and two-level recursion only"}))


if __name__ == "__main__":
    main()
