"""Check full-signature publication without executing or generating proofs."""
import csv
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent / "aes128-instruction/full-proof"


def module(name):
    spec = importlib.util.spec_from_file_location(f"full_proof_{name}", ROOT / f"{name}.py")
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


class FullProofArchiveTests(unittest.TestCase):
    def test_should_exclude_machine_paths_and_bulk_logs_when_publishing(self):
        manifest = json.loads((ROOT / "publication-sha256.json").read_text())
        self.assertGreater(len(manifest), 30)
        for name in manifest:
            path = ROOT / name
            self.assertLess(path.stat().st_size, 500_000, name)
            self.assertNotIn("__pycache__", path.parts)
            self.assertFalse(name.endswith((".samples.jsonl", ".systemd-run.txt", ".zip", ".pyc")))
            if path.suffix != ".proof":
                self.assertNotIn(b"/home/", path.read_bytes(), name)
                self.assertNotIn(b"/Users/", path.read_bytes(), name)

    def test_should_validate_without_build_artifacts_or_writing_evidence(self):
        before = {p: p.read_bytes() for p in ROOT.rglob("*")
                  if p.is_file() and "__pycache__" not in p.parts}
        module("validate").main()
        self.assertTrue(all(p.read_bytes() == data for p, data in before.items()))

    def test_should_match_csv_when_raw_measurements_are_read(self):
        analysis = module("analyze")
        with (ROOT / "evidence/results.csv").open(newline="") as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual(len(rows), 7)
        for row in rows:
            name = row["stage"]
            resource = json.loads((ROOT / f"evidence/{name}.resources.json").read_text())
            output = analysis.read_jsonlines(ROOT / f"evidence/{name}.stdout")
            actual = analysis.resource_row(resource, analysis.trace(name), output)
            self.assertEqual({k: "" if v is None else str(v) for k, v in actual.items()}, row)

    def test_should_reject_corrupted_proof_when_hash_manifest_is_checked(self):
        validator = module("validate")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            proof = root / "proof.bin"
            proof.write_bytes(b"changed")
            manifest = {"proof.bin": hashlib.sha256(b"original").hexdigest()}
            with self.assertRaises(AssertionError):
                validator.check_hashes(root, manifest)

    def test_should_rederive_all_csv_values_when_retained_raw_records_are_analyzed(self):
        analysis = module("analyze")
        with tempfile.TemporaryDirectory() as directory:
            evidence = Path(directory)
            for path in (ROOT / "evidence").iterdir():
                if path.name.endswith((".resources.json", ".stdout", ".stderr")):
                    shutil.copyfile(path, evidence / path.name)
            with patch.object(analysis, "EVIDENCE", evidence), patch("builtins.print"):
                analysis.main()
            for name in ("results.csv", "layout.csv", "tables.csv", "phases.csv"):
                with (evidence / name).open(newline="") as actual:
                    with (ROOT / "evidence" / name).open(newline="") as expected:
                        self.assertEqual(list(csv.DictReader(actual)), list(csv.DictReader(expected)), name)

    def test_should_refuse_archived_stage_before_starting_subprocess(self):
        runner = module("run")
        with patch("sys.argv", ["run.py", "prove-32g", "--evidence", str(ROOT / "evidence")]):
            with patch.object(runner.subprocess, "run") as launch:
                with self.assertRaisesRegex(ValueError, "already exists"):
                    runner.main()
                launch.assert_not_called()

    def test_should_require_attributable_stop_before_escalation(self):
        runner = module("run")
        with tempfile.TemporaryDirectory() as directory:
            evidence = Path(directory)
            prior = evidence / "prove-8g.resources.json"
            prior.write_text(json.dumps({"status": "completed", "oom_kill": 0, "timed_out": False}))
            with self.assertRaisesRegex(ValueError, "resource stop"):
                runner.guard("prove-32g", evidence)
            prior.write_text(json.dumps({"status": "completed", "oom_kill": 1, "timed_out": False}))
            with self.assertRaisesRegex(ValueError, "stopping evidence"):
                runner.guard("prove-32g", evidence)
            (evidence / "escalation.json").write_text("{}")
            runner.guard("prove-32g", evidence)


if __name__ == "__main__":
    unittest.main()
