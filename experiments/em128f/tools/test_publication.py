"""Fast checks of public inputs, measured claims and source provenance."""
import csv
import hashlib
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class PublicationTests(unittest.TestCase):
    def test_should_match_pinned_bytes_when_loading_public_vectors(self):
        manifest = json.loads((ROOT / "inputs/manifest.json").read_text())
        self.assertEqual(len(manifest["files"]), 6)
        for name, expected in manifest["files"].items():
            value = (ROOT / "inputs" / name).read_bytes()
            self.assertEqual(len(value), expected["bytes"])
            self.assertEqual(hashlib.sha256(value).hexdigest(), expected["sha256"])

    def test_should_preserve_copied_source_when_loading_provenance(self):
        for entry in json.loads((ROOT / "provenance.json").read_text())["files"]:
            value = (ROOT / entry["path"]).read_bytes()
            self.assertEqual(hashlib.sha256(value).hexdigest(), entry["published_sha256"], entry["path"])

    def test_should_keep_full_proofs_unknown_when_reading_measurements(self):
        with (ROOT / "evidence/results.csv").open() as stream:
            rows = list(csv.DictReader(stream))
        full = [row for row in rows if row["scope"] == "full_signature_zk"]
        self.assertEqual(len(full), 2)
        for row in full:
            self.assertEqual(row["final_proof_bytes"], "unmeasured")
            self.assertEqual(row["leaf_proving_ns"], "unmeasured")

    def test_should_verify_partial_fixture_identity_when_reading_proof(self):
        proof = (ROOT / "evidence/boundary-level2.proof").read_bytes()
        self.assertEqual(len(proof), 278696)
        self.assertEqual(hashlib.sha256(proof).hexdigest(),
                         "cb422f90571625189b5d0ce5dff5014199c53e5386a350e215f212d158ec2f4e")
        summary = json.loads((ROOT / "evidence/boundary-summary.json").read_text())
        self.assertFalse(summary["final_verification"]["full_signature"])


if __name__ == "__main__":
    unittest.main()
