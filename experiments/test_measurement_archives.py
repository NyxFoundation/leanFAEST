"""Fast checks of published measurements; never execute or generate a proof."""
import csv
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent
FULL = ROOT / "aes128-instruction/full-exec"
CONTROLS = ROOT / "single-signature-controls"


def document(path):
    return json.loads(path.read_text())


def rows(path):
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))


class MeasurementArchiveTests(unittest.TestCase):
    def test_should_refuse_existing_evidence_before_launching_a_measurement(self):
        spec = importlib.util.spec_from_file_location("full_run", FULL / "run.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        with tempfile.TemporaryDirectory() as directory:
            saved = Path(directory) / "saved.stdout"
            saved.write_text("original measurement")
            with patch("sys.argv", ["run.py", "--evidence", directory]):
                with patch.object(module, "run") as run:
                    with self.assertRaisesRegex(ValueError, "empty evidence directory"):
                        module.main()
                    run.assert_not_called()
            self.assertEqual(saved.read_text(), "original measurement")

    def test_should_match_published_hashes_when_archives_are_intact(self):
        for root, name in ((FULL, "artifact-sha256.json"),
                           (CONTROLS, "publication-sha256.json")):
            manifest = document(root / name)
            self.assertGreater(len(manifest), 30)
            for relative, expected in manifest.items():
                path = root / relative
                self.assertTrue(path.resolve().is_relative_to(root.resolve()))
                self.assertLess(path.stat().st_size, 500_000, relative)
                self.assertNotIn(path.suffix, (".zip", ".profile", ".pyc"))
                data = path.read_bytes()
                self.assertEqual(hashlib.sha256(data).hexdigest(), expected, relative)
                if path.suffix != ".bin":
                    self.assertNotIn(b"/home/", data, relative)
                    self.assertNotIn(b"/Users/", data, relative)

    def test_should_match_raw_records_when_execution_csv_is_loaded(self):
        archive = FULL / "evidence"
        measured = rows(archive / "results.csv")
        self.assertEqual(len(measured), 8)
        for row in measured:
            label = f'full-ab-{row["variant"]}-{row["case"]}'
            setup, execution = [json.loads(line) for line in
                                (archive / f"{label}.stdout").read_text().splitlines()]
            resource = document(archive / f"{label}.resources.json")
            self.assertEqual(resource["exit_code"], 0)
            self.assertEqual(resource["cgroup_swap_peak_bytes"], 0)
            self.assertEqual(row["accepted"], str(execution["accepted"]))
            self.assertEqual(execution["accepted"], row["case"] == "original")
            self.assertEqual(row["proof"], "not_run")
            self.assertEqual(row["memory_limit_bytes"], resource["cgroup_memory_max"])
            if row["case"] == "original":
                self.assertEqual(int(row["cycles"]), execution["cycles"])
                self.assertEqual(int(row["dynamic_aes128_enc"]), execution["dynamic_aes128_enc"])
            self.assertEqual(int(row["execution_ns"]), execution["execution_ns"])
            self.assertEqual(int(row["compile_ns"]), setup["compile_ns"])
            self.assertEqual(int(row["wall_ns"]), resource["elapsed_ns"])
            self.assertEqual(int(row["peak_process_rss_bytes"]),
                             resource["kernel_peak_process_rss_bytes"])

    def test_should_preserve_execution_scope_when_comparing_variants(self):
        summary = document(FULL / "evidence/summary.json")
        comparison = summary["comparison"]
        self.assertEqual(summary["scope"], "execution_only_no_proof")
        self.assertEqual(summary["positive_runs_per_variant"], 1)
        self.assertEqual(comparison["baseline_cycles"], 44_310_496)
        self.assertEqual(comparison["opcode_cycles"], 15_237_764)
        self.assertEqual(comparison["delta_cycles"], -29_072_732)
        self.assertEqual(sum(comparison["dynamic_aes_by_site"].values()), 22_802)
        self.assertEqual(sum(v["paired"] - v["opcode"] for v in
                             comparison["changed_function_cycles"].values()), 29_072_732)
        self.assertAlmostEqual(comparison["opcode_over_baseline"],
                               15_237_764 / 44_310_496)
        for key, value in rows(FULL / "evidence/comparison.csv")[0].items():
            self.assertEqual(float(value), comparison[key])

    def test_should_match_control_records_when_saved_proofs_are_loaded(self):
        spec = importlib.util.spec_from_file_location("controls", CONTROLS / "summarize.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        measured = rows(CONTROLS / "results.csv")
        for scheme, row in zip(("xmss", "sphincs"), measured, strict=True):
            actual = module.row_for(scheme)
            self.assertEqual({key: str(value) for key, value in actual.items()}, row)
        end = document(CONTROLS / "xmss/check.resources.json")
        start = document(CONTROLS / "sphincs/case.preflight.json")
        self.assertLess(end["started_monotonic_ns"] + end["wall_ns"], start["monotonic_ns"])

    def test_should_preserve_original_inputs_and_runner_when_publishing(self):
        original = document(CONTROLS / "provenance.json")["artifact_sha256"]
        for name in ("Cargo.lock", "src/main.rs", "rust-toolchain.toml", "measure.py",
                     "xmss/fixture.bin", "xmss/message.bin",
                     "sphincs/fixture.bin", "sphincs/message.bin"):
            self.assertEqual(hashlib.sha256((CONTROLS / name).read_bytes()).hexdigest(),
                             original[name], name)
        for name, expected in document(FULL / "support-sha256.json").items():
            self.assertEqual(hashlib.sha256((FULL / "support" / name).read_bytes()).hexdigest(),
                             expected, name)


if __name__ == "__main__":
    unittest.main()
