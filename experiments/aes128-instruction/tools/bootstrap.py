"""Apply verified local patches to an archived pinned leanVM, without changing upstream."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[1]
PIN = "05d8a464e96ee79132fdfc3ca9323ea6b427f76f"
URL = "https://github.com/leanEthereum/leanVM.git"


def run(*args, cwd=None):
    return subprocess.check_output(args, cwd=cwd, stderr=subprocess.STDOUT)


def source_repo(source):
    if source is not None:
        return source.resolve()
    source = ROOT / ".deps/source.git"
    if not source.exists():
        run("git", "init", "--bare", "--quiet", str(source))
    if subprocess.run(["git", "-C", str(source), "cat-file", "-e", PIN],
                      stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode:
        run("git", "-C", str(source), "fetch", "--depth=1", URL, PIN)
    return source


def unpack(source, destination):
    archive = run("git", "-C", str(source), "archive", PIN)
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        tar.extractall(destination, filter="data")


def patches(destination):
    manifest = json.loads((ROOT / "patches/manifest.json").read_text())
    if manifest["revision"] != PIN or manifest["upstream"] != URL:
        raise ValueError("unexpected dependency pin")
    for entry in manifest["patches"]:
        name = entry["patch"]
        if Path(name).name != name or not name.endswith(".patch"):
            raise ValueError("invalid patch name")
        path = ROOT / "patches" / name
        if hashlib.sha256(path.read_bytes()).hexdigest() != entry["sha256"]:
            raise ValueError("patch checksum mismatch")
        run("patch", "--batch", "--forward", "--fuzz=0", "-p1", "-i", str(path), cwd=destination)
    return manifest


def install(source):
    (ROOT / ".deps").mkdir(exist_ok=True)
    source = source_repo(source)
    target = ROOT / ".deps/leanvm"
    with tempfile.TemporaryDirectory(dir=ROOT / ".deps", prefix="archive-") as temporary:
        tree = Path(temporary)
        unpack(source, tree)
        manifest = patches(tree)
        if target.exists():
            for file in tree.rglob("*"):
                if file.is_file() and (not (target / file.relative_to(tree)).is_file()
                                       or file.read_bytes() != (target / file.relative_to(tree)).read_bytes()):
                    raise ValueError("existing dependency differs from the pinned patch; refusing to overwrite")
        else:
            shutil.copytree(tree, target)
    (ROOT / ".deps/provenance.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps({"revision": PIN, "patches": len(manifest["patches"]), "upstream_modified": False}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, help="read a local Git object store instead of fetching the public pin")
    install(parser.parse_args().source)
