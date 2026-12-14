"""Equivalent PRG layout optimization, applied to either AES round implementation."""
import re
from reference_check import ROOT


def transform(source, checked_key=False, balanced_bounds=False, fixed_tables=False):
    start, end = source.index("def prg_blocks("), source.index("def aes_tables(")
    source = source[:start] + (ROOT / "dsl/prg_prepared.py").read_text() + "\n\n" + source[end:]
    source = source.replace("def aes_block(", "@inline\ndef aes_block(")
    for name in ("expand_node", "commitment_leaf", "commitment_instance", "vole_leaf", "vole_instance"):
        pattern = rf"(def {name}\(.*)iv: StackBuf\(4\)(.*\):)"
        source, count = re.subn(pattern, r"\1iv\2", source)
        assert count == 1, name
    source = source.replace("const(2303 + instance)", "GEN ** (2311 + instance)")
    source = source.replace("const(2147483648 + instance)", "GEN ** (2328 + instance)")
    if checked_key:
        start = source.index("@inline\ndef key_schedule(")
        end = source.index("\n\n", source.index("    return rk", start))
        source = source[:start] + (ROOT / "dsl/key_schedule_paired.py").read_text() + source[end:]
    if balanced_bounds:
        old = "    for j in unroll(0, 4):\n        for t in unroll(0, 4):\n            assert log(aw[4 * j + t]) < 256"
        new = """    for byte in unroll(0, 16):
        if const(sub // 32 == 0):
            if const(byte // 2 == 0):
                byte_exponent_bound(aw[byte])
            else:
                assert log(aw[byte]) < 256
        else:
            assert log(aw[byte]) < 256"""
        assert source.count(old) == 1
        source = source.replace(old, new) + "\n" + (ROOT / "dsl/range_balanced.py").read_text()
    if fixed_tables:
        source = "FIXED_AES_BASE = GEN ** 2\n" + fixed_lookups(source)
        source += "\n@inline\ndef fixed_aes_lookup(address, offset: Const):\n    return address[GEN ** (2 + offset)]\n"
    return source


def main_lines(lines):
    output = []
    for line in lines:
        if line.startswith("    aes_iv = "):
            output.extend([line, "    prepared_iv = prepare_prg(aes_iv)"])
            continue
        if any(f"{name}(" in line for name in ("expand_node", "commitment_instance", "vole_instance")) and line.lstrip() != line:
            line = line.replace(", aes_iv,", ", prepared_iv,")
            line = line.replace("const(parent))", "GEN ** (8 + parent))")
        output.append(line)
    return output


def fixed_table_main(lines):
    # Main starts at memory cell 0; its first StackBuf starts at frame offset 2.
    # The address assertion checks this compiler-dependent placement explicitly.
    setup = ["    fixed_aes_tables = StackBuf(3584)", "    for byte in unroll(0, 256):"]
    for offset, name in ((0, "T0C"), (256, "T1C"), (512, "T2C"), (768, "T3C"),
                         (1024, "SC"), (1280, "S0C"), (1536, "S1C"), (1792, "S2C"), (2048, "S3C")):
        setup.append(f"        fixed_aes_tables[{offset} + byte] = {name}[byte]")
    setup += ["        for position in unroll(0, 4):",
              "            fixed_aes_tables[2560 + 256 * position + byte] = const(byte * 2 ** (8 * position))",
              "    table_address = addr(fixed_aes_tables)", "    assert table_address == FIXED_AES_BASE"]
    output = lines[:2] + setup + lines[2:]
    return [line.replace("    tabs = aes_tables()", "    tabs = FIXED_AES_BASE") for line in output]


def fixed_lookup(index):
    depth = 0
    for i, char in enumerate(index):
        if char in "([":
            depth += 1
        elif char in ")]":
            depth -= 1
        elif char == "*" and depth == 0 and index[i - 1:i] != "*" and index[i + 1:i + 2] != "*":
            left, right = index[:i].strip(), index[i + 1:].strip()
            assert left.startswith("GEN ** "), index
            exponent = left[len("GEN ** "):]
            return f"fixed_aes_lookup({right}, {exponent})"
    return f"FIXED_AES_BASE[{index}]"


def fixed_lookups(source):
    output = ""
    while "tabs[" in source:
        start = source.index("tabs[")
        output += source[:start]
        depth, end = 1, start + 5
        while depth:
            depth += (source[end] == "[") - (source[end] == "]")
            end += 1
        output += fixed_lookup(source[start + 5:end - 1])
        source = source[end:]
    return output + source
