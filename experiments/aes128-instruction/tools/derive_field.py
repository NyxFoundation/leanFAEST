"""Recompute the AES polynomial embedding and affine linearized polynomial."""
import json


def multiply(a, b, bits, reduction):
    result = 0
    while b:
        if b & 1:
            result ^= a
        b >>= 1
        a <<= 1
        if a >> bits:
            a ^= (1 << bits) | reduction
    return result


def power(a, n, bits=64, reduction=0x1B):
    result = 1
    while n:
        if n & 1:
            result = multiply(result, a, bits, reduction)
        a = multiply(a, a, bits, reduction)
        n >>= 1
    return result


def constants():
    subgroup = power(2, ((1 << 64) - 1) // 255)
    roots = [power(subgroup, i) for i in range(255)
             if power(power(subgroup, i), 8) ^ power(power(subgroup, i), 4)
             ^ power(power(subgroup, i), 3) ^ power(subgroup, i) ^ 1 == 0]
    assert len(set(roots)) == 8
    root = min(roots)
    basis = [power(root, i) for i in range(8)]
    def embed(byte):
        value = 0
        for bit in range(8):
            if byte >> bit & 1:
                value ^= basis[bit]
        return value
    def affine(value):
        result = value
        for shift in range(1, 5):
            result ^= ((value << shift) | (value >> (8 - shift))) & 255
        return result
    matrix = [[power(1 << bit, 1 << j, 8) for j in range(8)]
              + [affine(1 << bit)] for bit in range(8)]
    for column in range(8):
        pivot = next(row for row in range(column, 8) if matrix[row][column])
        matrix[column], matrix[pivot] = matrix[pivot], matrix[column]
        inverse = power(matrix[column][column], 254, 8)
        matrix[column] = [multiply(x, inverse, 8, 0x1B) for x in matrix[column]]
        for row in range(8):
            if row != column:
                factor = matrix[row][column]
                matrix[row] = [x ^ multiply(factor, y, 8, 0x1B)
                               for x, y in zip(matrix[row], matrix[column])]
    coefficients = [embed(matrix[j][8]) for j in range(8)]
    for value in range(256):
        actual = 0
        for j, coefficient in enumerate(coefficients):
            actual ^= multiply(coefficient, power(embed(value), 1 << j), 64, 0x1B)
        assert actual == embed(affine(value))
    return {"root": root, "basis": basis, "affine": coefficients}


if __name__ == "__main__":
    print(json.dumps(constants(), indent=2))
