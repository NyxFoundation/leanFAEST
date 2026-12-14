"""FAEST's unchanged polynomial field and the explicit leanVM coordinate map."""
import json
import re
from reference_check import ROOT


def mul(a, b):
    result = 0
    while b:
        if b & 1:
            result ^= a
        high = a >> 127
        a = ((a << 1) & ((1 << 128) - 1)) ^ (0x87 if high else 0)
        b >>= 1
    return result


def xor(values):
    result = 0
    for value in values:
        result ^= value
    return result


def words(data, size=16):
    assert len(data) % size == 0
    return [int.from_bytes(data[i:i + size], "little") for i in range(0, len(data), size)]


def constants():
    fields = (ROOT / "vendor/faest/fields_constants.c").read_text()
    body = fields.split("const uint8_t bf128_alpha", 1)[1].split("=", 1)[1].split(";", 1)[0]
    alpha = [1] + words(bytes(int(v, 16) for v in re.findall(r"0x[0-9a-f]{2}", body)))
    aes = (ROOT / "vendor/faest/faest_aes.c.in").read_text()
    body = aes.split("const uint8_t bf_c_bytes[9][BF128_NUM_BYTES]", 1)[1].split("=", 1)[1].split(";", 1)[0]
    zeta = words(bytes(int(v, 16) for v in re.findall(r"0x[0-9a-f]{2}", body)))
    assert len(alpha) == 8 and len(zeta) == 9
    return alpha, zeta


def map_value(value, columns):
    return xor(column for bit, column in enumerate(columns) if (value >> bit) & 1)


def guest_constants():
    data = json.loads((ROOT / "out/field-map.json").read_text())
    columns = list(map(int, data["columns"]))
    alpha, zeta = constants()
    arrays = {"FIELD_MAP": columns, "FIELD_INVERSE": list(map(int, data["inverse"])),
              "BYTE_ALPHA": [map_value(v, columns) for v in alpha],
              "SBOX_ZETA": [map_value(v, columns) for v in zeta]}
    return "\n".join(f"{key} = {value}" for key, value in arrays.items()) + "\n"
