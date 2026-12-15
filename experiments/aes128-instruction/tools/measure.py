"""Reuse the repository's process/cgroup measurement implementation."""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
path = ROOT.parent / "em128f/tools/measure.py"
spec = importlib.util.spec_from_file_location("em128f_measure", path)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
module.ROOT = ROOT

if __name__ == "__main__":
    module.main()
