#ifndef EXPERIMENT_TRACE_H
#define EXPERIMENT_TRACE_H
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>

static FILE* trace_open(const char* name, const char* mode) {
  const char* directory = getenv("FAEST_TRACE_DIR");
  if (!directory) return NULL;
  char path[1024];
  if (snprintf(path, sizeof(path), "%s/%s.bin", directory, name) >= (int)sizeof(path)) abort();
  FILE* file = fopen(path, mode);
  if (!file) abort();
  return file;
}

static void trace_data(const char* name, const uint8_t* bytes, size_t length) {
  FILE* file = trace_open(name, "wb");
  if (!file) return;
  if (fwrite(bytes, 1, length, file) != length || fclose(file)) abort();
}

static void trace_word(FILE* file, uint32_t value) {
  const uint8_t bytes[] = {value, value >> 8, value >> 16, value >> 24};
  if (fwrite(bytes, 1, 4, file) != 4) abort();
}

static void trace_prg(unsigned kind, const uint8_t* key, const uint8_t* iv,
                      uint32_t tweak, const uint8_t* out, unsigned security, size_t length) {
  FILE* file = trace_open("prg", "ab");
  if (!file) return;
  if (security != 128 || length > 4096) abort();
  trace_word(file, kind);
  trace_word(file, tweak);
  trace_word(file, (uint32_t)length);
  if (fwrite(key, 1, 16, file) != 16 || fwrite(iv, 1, 16, file) != 16 ||
      fwrite(out, 1, length, file) != length || fclose(file)) abort();
}
#endif
