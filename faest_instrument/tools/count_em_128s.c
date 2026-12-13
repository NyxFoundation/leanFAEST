/* Reference driver: faest_em_128s_verify over the pinned KAT triple with the counters dumped.
 *
 * Build (with the instrumented tree, counters are defined in faest_instrument/utils.c):
 *   meson setup build -Daesni=disabled -Dopenssl=disabled -Darm-aes=disabled -DSHA3=opt64
 *   ninja -C build
 *   clang -O2 -std=c11 -D_GNU_SOURCE -DHAVE_CONFIG_H -DFAEST_STATIC \
 *     -I. -Ibuild -Ibuild/faest_em_128s -Isha3 -Isha3/opt64 \
 *     -o tmp_count_em_128s tools/count_em_128s.c build/libfaest.a \
 *     build/libfaest_no_random.a build/faest_em_128s/libfaest_em_128s.a -lm
 *   ./tmp_count_em_128s <pk> <msg> <sig>
 */
#include <stdio.h>
#include <stdlib.h>
#include "faest_em_128s.h"
extern uint64_t fc_aes_ks, fc_aes_block, fc_keccak, fc_bf128_mul, fc_bf128_mul64;

static unsigned char* read_file(const char* path, size_t* len) {
  FILE* f = fopen(path, "rb");
  if (!f) { perror(path); exit(1); }
  fseek(f, 0, SEEK_END); *len = ftell(f); fseek(f, 0, SEEK_SET);
  unsigned char* buf = malloc(*len);
  if (fread(buf, 1, *len, f) != *len) { exit(1); }
  fclose(f);
  return buf;
}

int main(int argc, char** argv) {
  size_t pk_len, msg_len, sig_len;
  unsigned char* pk = read_file(argv[1], &pk_len);
  unsigned char* msg = read_file(argv[2], &msg_len);
  unsigned char* sig = read_file(argv[3], &sig_len);
  fc_aes_ks = fc_aes_block = fc_keccak = fc_bf128_mul = fc_bf128_mul64 = 0;
  int rc = faest_em_128s_verify(pk, msg, msg_len, sig, sig_len);
  printf("verify rc = %d\n", rc);
  printf("AES128 key schedules : %llu\n", (unsigned long long)fc_aes_ks);
  printf("AES128 blocks        : %llu\n", (unsigned long long)fc_aes_block);
  printf("Keccak-f permutations: %llu\n", (unsigned long long)fc_keccak);
  printf("bf128 muls           : %llu\n", (unsigned long long)fc_bf128_mul);
  printf("bf128 mul_64         : %llu\n", (unsigned long long)fc_bf128_mul64);
  return rc != 0;
}
