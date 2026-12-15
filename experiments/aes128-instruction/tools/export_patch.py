"""Export the isolated working copy as one reviewable patch per upstream file."""
import argparse
import difflib
import hashlib
import io
import json
from pathlib import Path
import subprocess
import tarfile

ROOT = Path(__file__).resolve().parents[1]
PIN = "05d8a464e96ee79132fdfc3ca9323ea6b427f76f"


def original(source):
    archive = subprocess.check_output(["git", "-C", str(source), "archive", PIN])
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        return {member.name: tar.extractfile(member).read()
                for member in tar.getmembers() if member.isfile()}


def export(source):
    before = original(source)
    tree = ROOT / ".deps/leanvm"
    paths = set(before) | {str(path.relative_to(tree)) for path in (tree / "crates").rglob("*.rs")}
    destination = ROOT / "patches"
    destination.mkdir(exist_ok=True)
    entries = []
    for path in sorted(paths):
        old = before.get(path, b"")
        new = (tree / path).read_bytes()
        if old == new:
            continue
        patch = "".join(difflib.unified_diff(old.decode().splitlines(True), new.decode().splitlines(True),
                                           fromfile="a/" + path if path in before else "/dev/null",
                                           tofile="b/" + path)).encode()
        name = path.replace("/", "__") + ".patch"
        (destination / name).write_bytes(patch)
        entries.append({"patch": name, "sha256": hashlib.sha256(patch).hexdigest(), "file": path})
    manifest = {"upstream": "https://github.com/leanEthereum/leanVM.git", "revision": PIN,
                "scope": "stable prover, native verifier, ISA and compiler only", "patches": entries}
    (destination / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps({"patch_files": len(entries), "upstream_revision": PIN}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path)
    export(parser.parse_args().source)
