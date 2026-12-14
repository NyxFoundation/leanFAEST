#define _POSIX_C_SOURCE 200809L
#include "faest_em_128f.h"
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

enum { PK = 32, SIG = 4170, MAX_MSG = 4096, REPEATS = 7, BATCH = 200 };

static size_t read_file(const char* prefix, const char* suffix, uint8_t* out, size_t max) {
  char path[512];
  if (snprintf(path, sizeof(path), "%s.%s.bin", prefix, suffix) >= (int)sizeof(path)) exit(2);
  FILE* file = fopen(path, "rb");
  if (!file) exit(2);
  const size_t count = fread(out, 1, max, file);
  if (ferror(file) || fgetc(file) != EOF) exit(2);
  fclose(file);
  return count;
}

static void write_file(const char* prefix, const char* suffix, const uint8_t* data, size_t size) {
  char path[512];
  if (snprintf(path, sizeof(path), "%s.%s.bin", prefix, suffix) >= (int)sizeof(path)) exit(2);
  FILE* file = fopen(path, "wbx");
  if (!file || fwrite(data, 1, size, file) != size || fclose(file)) exit(2);
}

static uint64_t now_ns(void) {
  struct timespec now;
  if (clock_gettime(CLOCK_MONOTONIC, &now)) exit(2);
  return (uint64_t)now.tv_sec * 1000000000 + (uint64_t)now.tv_nsec;
}

static int verify(const uint8_t* pk, const uint8_t* msg, size_t len, const uint8_t* sig, size_t size) {
  return faest_em_128f_verify(pk, msg, len, sig, size);
}

static void mutation(const char* test, uint8_t* target, const uint8_t* pk,
                     const uint8_t* msg, size_t len, const uint8_t* sig) {
  *target ^= 1;
  const int result = verify(pk, msg, len, sig, SIG);
  *target ^= 1;
  printf("test,%s,%d\n", test, result);
  if (result == 0) exit(3);
}

static void validate(uint8_t* pk, uint8_t* msg, size_t len, uint8_t* sig) {
  const int original = verify(pk, msg, len, sig, SIG);
  printf("test,original,%d\n", original);
  if (original || !len) exit(3);
  mutation("message_bit", msg, pk, msg, len, sig);
  mutation("pk_input_bit", pk, pk, msg, len, sig);
  mutation("pk_output_bit", pk + 16, pk, msg, len, sig);
  const size_t positions[] = {0, 128, 1600, 2600, 3000, 4134, 4150, 4166};
  for (size_t i = 0; i < sizeof(positions) / sizeof(positions[0]); ++i) {
    char name[40];
    snprintf(name, sizeof(name), "signature_bit_%zu", positions[i]);
    mutation(name, sig + positions[i], pk, msg, len, sig);
  }
  const size_t lengths[] = {0, SIG - 1, SIG + 1};
  for (size_t i = 0; i < sizeof(lengths) / sizeof(lengths[0]); ++i) {
    const int result = verify(pk, msg, len, sig, lengths[i]);
    printf("test,signature_length_%zu,%d\n", lengths[i], result);
    if (result == 0) exit(3);
  }
}

static void benchmark(const uint8_t* pk, const uint8_t* msg, size_t len, const uint8_t* sig) {
  for (unsigned i = 0; i < 32; ++i) if (verify(pk, msg, len, sig, SIG)) exit(3);
  for (unsigned repeat = 0; repeat < REPEATS; ++repeat) {
    const uint64_t start = now_ns();
    for (unsigned i = 0; i < BATCH; ++i) if (verify(pk, msg, len, sig, SIG)) exit(3);
    const uint64_t elapsed = now_ns() - start;
    printf("native,%u,%u,%llu,%.3f\n", repeat, BATCH,
           (unsigned long long)elapsed, (double)elapsed / BATCH);
  }
}

static void generate(const char* prefix) {
  uint8_t pk[PK], sk[32], sig[SIG];
  const uint8_t message[] = "Independent FAEST-EM-128f v3 functional validation on leanVM.";
  size_t size = sizeof(sig);
  if (faest_em_128f_keygen(pk, sk)) exit(3);
  if (faest_em_128f_sign(sk, message, sizeof(message) - 1, sig, &size) || size != SIG) exit(3);
  faest_em_128f_clear_private_key(sk);
  if (verify(pk, message, sizeof(message) - 1, sig, size)) exit(3);
  write_file(prefix, "pk", pk, sizeof(pk));
  write_file(prefix, "message", message, sizeof(message) - 1);
  write_file(prefix, "sig", sig, sizeof(sig));
}

int main(int argc, char** argv) {
  if (argc != 3) return 2;
  if (!strcmp(argv[1], "generate")) { generate(argv[2]); return 0; }
  if (strcmp(argv[1], "verify") && strcmp(argv[1], "once")) return 2;
  uint8_t pk[PK], msg[MAX_MSG], sig[SIG];
  if (read_file(argv[2], "pk", pk, sizeof(pk)) != PK) return 2;
  if (read_file(argv[2], "sig", sig, sizeof(sig)) != SIG) return 2;
  const size_t len = read_file(argv[2], "message", msg, sizeof(msg));
  if (!strcmp(argv[1], "once")) {
    const int result = verify(pk, msg, len, sig, SIG);
    printf("test,original,%d\n", result);
    return result ? 3 : 0;
  }
  validate(pk, msg, len, sig);
  benchmark(pk, msg, len, sig);
  return 0;
}
