# faest_instrument: the instrumented faest-ref copy

A copy of the faest-ref tree @ `d2f15dd7...` with op counters at the AES / Keccak / field-mul
chokepoints (`FaestCount.h`; the counters live in `utils.c`, `aes.c`,
`sha3/opt64/KeccakP-1600-opt64.c`, `fields_*.c`). The count drivers live in `tools/count_*.c`
(one per 128-bit variant); they run `faest_<variant>_verify` over a pinned KAT triple and dump
the counters.

Reproduce:
```sh
meson setup build -Daesni=disabled -Dopenssl=disabled -Darm-aes=disabled -DSHA3=opt64
ninja -C build
clang -O2 -std=c11 -D_GNU_SOURCE -DHAVE_CONFIG_H -DFAEST_STATIC -I. -Ibuild -Ibuild/faest_128s \
  -Isha3 -Isha3/opt64 -o tmp_count_128s tools/count_128s.c build/libfaest.a \
  build/libfaest_no_random.a build/faest_128s/libfaest_128s.a -lm
./tmp_count_128s <pk> <msg> <sig>
```
The reference KAT triples live in `../artifacts/`.
