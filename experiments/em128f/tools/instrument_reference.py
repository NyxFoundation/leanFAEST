"""Create an instrumented copy. It is a differential oracle only, never a guest oracle."""
import pathlib
import shutil

ROOT = pathlib.Path(__file__).resolve().parents[1]
SOURCE = ROOT / "vendor/faest"
DEST = ROOT / "vendor/faest-trace"


def once(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"patch anchor is not unique: {old[:60]}")
    return text.replace(old, new)


def verifier():
    path = DEST / "faest_impl.c"
    text = path.read_text()
    prefix, body = text.split("int faest_verify(", 1)
    points = [
        ("  // line 2\n", '  trace_data("mu", mu, 32);\n'),
        ("  // line 6\n", '  trace_data("iv", iv, 16);\n'),
        ("  // it is actually lambda", '  trace_data("hcom", hcom, 32);\n'
         '  trace_data("Delta", Delta, 16);\n  trace_data("q_bar", q_bar, 160);\n'),
        ("  free_matrix(&Q);\n\n  // line 9", '  FILE* trace_q = trace_open("Q_row", "wb");\n'
         '  if (trace_q) {\n    for (unsigned row = 0; row < ell + N_MASK; ++row)\n'
         '      if (fwrite(matrix_row(&Q_row, row), 1, 16, trace_q) != 16) abort();\n'
         '    if (fclose(trace_q)) abort();\n  }\n'),
        ("  // line 10\n", '  trace_data("chall_1", chall_1, 136);\n'),
        ("    // line 15\n", '    trace_data("v_tilde", d, 64);\n'),
        ("  // line 18\n", '  trace_data("chall_2", chall_1, 56);\n'),
        ("  free_matrix(&Q_row);\n\n  // line 19", '  trace_data("a0_tilde", a0_tilde, 16);\n'),
        ("  // Step 21\n", '  trace_data("chall_3_computed", chall_1, 16);\n'),
    ]
    for anchor, insertion in points:
        body = once(body, anchor, insertion + anchor)
    path.write_text('#include "experiment_trace.h"\n' + prefix + "int faest_verify(" + body)


def aes():
    path = DEST / "aes.c"
    text = path.read_text()
    for function in ("prg", "prg_2_lambda", "prg_4_lambda"):
        text = once(text, f"void {function}(", f"static void original_{function}(")
    text = '#include "experiment_trace.h"\n' + text
    text += """
void prg(const uint8_t* key, const uint8_t* iv, uint32_t tweak, uint8_t* out,
         unsigned int security, size_t length) {
  original_prg(key, iv, tweak, out, security, length);
  trace_prg(0, key, iv, tweak, out, security, length);
}
void prg_2_lambda(const uint8_t* key, const uint8_t* iv, uint32_t tweak,
                  uint8_t* out, unsigned int security) {
  original_prg_2_lambda(key, iv, tweak, out, security);
  trace_prg(2, key, iv, tweak, out, security, security / 4);
}
void prg_4_lambda(const uint8_t* key, const uint8_t* iv, uint32_t tweak,
                  uint8_t* out, unsigned int security) {
  original_prg_4_lambda(key, iv, tweak, out, security);
  trace_prg(4, key, iv, tweak, out, security, security / 2);
}
"""
    path.write_text(text)


def main():
    if DEST.exists():
        raise ValueError("instrumented source already exists; preserve it")
    shutil.copytree(SOURCE, DEST)
    shutil.copyfile(ROOT / "native/trace.h", DEST / "experiment_trace.h")
    verifier()
    aes()


if __name__ == "__main__":
    main()
