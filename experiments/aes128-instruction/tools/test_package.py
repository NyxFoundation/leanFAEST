import hashlib
import json
from pathlib import Path
import re
import tempfile
import unittest
from unittest.mock import patch

import bootstrap
from derive_field import constants

ROOT = Path(__file__).resolve().parents[1]


class PackageTests(unittest.TestCase):
    def test_should_match_manifest_checksums_and_retain_protocol_bounds(self):
        manifest = json.loads((ROOT / "patches/manifest.json").read_text())
        self.assertEqual(manifest["revision"], bootstrap.PIN)
        self.assertEqual(manifest["upstream"], bootstrap.URL)
        for entry in manifest["patches"]:
            self.assertEqual(hashlib.sha256((ROOT / "patches" / entry["patch"]).read_bytes()).hexdigest(), entry["sha256"])
        source = ROOT / ".deps/leanvm/crates/verifier/src"
        self.assertIn("MAX_STACKED_CLAIMS: usize = 512;", (source / "lib.rs").read_text())
        self.assertIn("BATCH_GRINDING_BITS: u32 = 13;", (source / "whir.rs").read_text())

    def test_should_rederive_the_embedded_aes_field_and_affine_map(self):
        derived = constants()
        source = (ROOT / ".deps/leanvm/crates/verifier/src/layout/aes128.rs").read_text()
        for name in ["BASIS", "AFFINE"]:
            text = re.search(rf"pub const {name}: \[u64; 8\] = \[(.*?)\];", source, re.S).group(1)
            values = list(map(int, re.findall(r"\d+", text)))
            self.assertEqual(values, derived[name.lower()])

    def test_should_refuse_a_corrupted_patch_before_applying_it(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "patches").mkdir()
            manifest = {"revision": bootstrap.PIN, "upstream": bootstrap.URL,
                        "patches": [{"patch": "test.patch", "sha256": "0" * 64}]}
            (root / "patches/manifest.json").write_text(json.dumps(manifest))
            (root / "patches/test.patch").write_text("corruption")
            with patch.object(bootstrap, "ROOT", root), patch.object(bootstrap, "run") as run:
                with self.assertRaisesRegex(ValueError, "checksum mismatch"):
                    bootstrap.patches(root)
                run.assert_not_called()

    def test_should_refuse_patch_path_traversal(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "patches").mkdir()
            manifest = {"revision": bootstrap.PIN, "upstream": bootstrap.URL,
                        "patches": [{"patch": "../escape.patch", "sha256": "0" * 64}]}
            (root / "patches/manifest.json").write_text(json.dumps(manifest))
            with patch.object(bootstrap, "ROOT", root):
                with self.assertRaisesRegex(ValueError, "invalid patch name"):
                    bootstrap.patches(root)


if __name__ == "__main__":
    unittest.main()
