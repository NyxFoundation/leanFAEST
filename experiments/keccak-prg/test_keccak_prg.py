"""Execute (never prove) the Keccak-PRG guest: two accepted vectors, signature
mutations with regenerated advice, and corrupted advice against the same source."""
import json
from pathlib import Path
import subprocess

from keccak_guest import HERE, build, full_guest

RUN = HERE.parent / "em128f/target/release/faest-run"


def execute(item, witness=None):
    path = witness or item["witness"]
    result = subprocess.run([str(RUN), "exec", item["guest"], str(path)],
                            capture_output=True, text=True, env={"RAYON_NUM_THREADS": "1"})
    lines = [json.loads(line) for line in result.stdout.splitlines() if line.startswith("{")]
    return result.returncode, lines[-1] if lines else None, result.stderr.strip()


def flip(position):
    def mutate(pk, msg, sig):
        sig = bytearray(sig)
        sig[position] ^= 1
        return pk, msg, bytes(sig)
    return mutate


def corrupt(item, stream, index):
    document = json.loads(Path(item["witness"]).read_text())
    document["witness"][stream][0][index] = str(int(document["witness"][stream][0][index]) ^ 1)
    path = full_guest.ROOT / f"inputs/{item['name']}-{stream}-{index}.json"
    path.write_text(json.dumps(document) + "\n")
    return path


def main():
    report = {}
    source = None
    for vector in ("keccak-a", "keccak-b"):
        item = build(vector, vector)
        code, result, error = execute(item)
        assert code == 0 and result["accepted"], (vector, error)
        report[vector] = result
        source = source or item["source_sha256"]
        assert item["source_sha256"] == source, "same-length vectors must share guest source"
    # 100: VOLE correction, 2000: declared commitment, 2600: opening seed, 1814: QuickSilver.
    for position in (100, 1814, 2000, 2600):
        name = f"keccak-a-sig{position}"
        item = build("keccak-a", name, flip(position))
        assert item["source_sha256"] == source
        code, _, error = execute(item)
        assert code != 0, (name, "accepted a mutated signature")
        report[name] = error.splitlines()[-1]
    item = build("keccak-a", "keccak-a")
    # qraw byte 3 feeds a PRG-checked cell; byte 89 the partially decomposed cell 5.
    for stream, index in (("qraw", 3), ("qraw", 89), ("signature", 2600)):
        code, _, error = execute(item, corrupt(item, stream, index))
        assert code != 0, (stream, index)
        report[f"corrupt-{stream}-{index}"] = error.splitlines()[-1]
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
