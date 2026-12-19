"""Fetch pinned public dependencies and build only local experiment copies."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
PINS = {
    "leanvm": ("https://github.com/leanEthereum/leanVM.git",
               "05d8a464e96ee79132fdfc3ca9323ea6b427f76f"),
    "faest": ("https://github.com/faest-sign/faest-ref.git",
              "d2f15dd7ff570ec00adb5bf0ceec4296a7d2109f"),
}


def run(*args, cwd=ROOT, capture=False):
    return subprocess.run(args, cwd=cwd, check=True, text=True,
                          stdout=subprocess.PIPE if capture else None).stdout


def checkout(name, url, revision):
    path = ROOT / ".deps" / name
    if not path.exists():
        path.mkdir(parents=True)
        run("git", "init", "--quiet", str(path))
        run("git", "remote", "add", "origin", url, cwd=path)
        run("git", "fetch", "--depth=1", "origin", revision, cwd=path)
        run("git", "checkout", "--detach", revision, cwd=path)
    actual = run("git", "rev-parse", "HEAD", cwd=path, capture=True).strip()
    remote = run("git", "remote", "get-url", "origin", cwd=path, capture=True).strip()
    dirty = run("git", "status", "--porcelain", cwd=path, capture=True).strip()
    if actual != revision or remote != url or dirty:
        raise ValueError(f"dependency {name} must match its clean pinned checkout")


def native_build(directory, source):
    build = ROOT / "build" / directory
    if not (build / "build.ninja").exists():
        run("meson", "setup", str(build), str(source), "--buildtype=release",
            "-Dbenchmarks=disabled", "-Ddocs=disabled", "-DSHA3=opt64")
    run("ninja", "-C", str(build), "-j1", "libfaest.so.2.0.0")
    run("cc", "-O3", "-std=c11", "-Wall", "-Wextra", "-Werror",
        f"-I{build}", f"-I{source}", "native/control.c", f"-L{build}",
        "-lfaest", f"-Wl,-rpath,{build}", "-o", f"build/{directory}-control")


def native():
    source = ROOT / "vendor/faest"
    if not (source / "meson.build").exists():
        # aes128-instruction/full-exec/prepare.py may already have copied two
        # byte-identical support files here, so the directory can exist without a tree.
        shutil.copytree(ROOT / ".deps/faest", source, ignore=shutil.ignore_patterns(".git"),
                        dirs_exist_ok=True)
    native_build("ref", source)
    shutil.copy2(ROOT / "build/ref-control", ROOT / "build/native-control")
    traced = ROOT / "vendor/faest-trace"
    if not traced.exists():
        from instrument_reference import main
        main()
    native_build("trace", traced)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("dependencies", "native"))
    args = parser.parse_args()
    for name in ("out", "logs", "guest", "build", "vendor"):
        (ROOT / name).mkdir(exist_ok=True)
    for name, (url, revision) in PINS.items():
        checkout(name, url, revision)
    if args.stage == "native":
        native()
    print(json.dumps({"stage": args.stage, "dependencies": PINS}))


if __name__ == "__main__":
    main()
