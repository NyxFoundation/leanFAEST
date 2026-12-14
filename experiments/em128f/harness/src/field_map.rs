//! Derive an explicit isomorphism from the FAEST polynomial field to leanVM E.
use verifier::E;
type Poly = Vec<E>;

fn trim(p: &mut Poly) {
    while p.last() == Some(&E::ZERO) {
        p.pop();
    }
}

fn rem(mut p: Poly, divisor: &[E]) -> Poly {
    let inverse = divisor.last().expect("nonzero divisor").inv();
    trim(&mut p);
    while p.len() >= divisor.len() {
        let at = p.len() - divisor.len();
        let scale = *p.last().unwrap() * inverse;
        for (i, v) in divisor.iter().enumerate() {
            p[at + i] += *v * scale;
        }
        trim(&mut p);
    }
    p
}

fn gcd(mut a: Poly, mut b: Poly) -> Poly {
    while !b.is_empty() {
        let next = rem(a, &b);
        a = b;
        b = next;
    }
    let inverse = a.last().unwrap().inv();
    a.iter_mut().for_each(|v| *v *= inverse);
    a
}

fn square_mod(p: &[E], modulus: &[E]) -> Poly {
    let mut result = vec![E::ZERO; p.len() * 2];
    for (i, value) in p.iter().enumerate() {
        result[2 * i] = value.square();
    }
    rem(result, modulus)
}

fn trace(alpha: E, modulus: &[E]) -> Poly {
    let mut power = vec![E::ZERO, alpha];
    let mut result = vec![E::ZERO; modulus.len()];
    for _ in 0..128 {
        for (i, value) in power.iter().enumerate() {
            result[i] += *value;
        }
        power = square_mod(&power, modulus);
    }
    trim(&mut result);
    result
}

fn root() -> E {
    let mut factor = vec![E::ZERO; 129];
    for i in [0, 1, 2, 7, 128] {
        factor[i] = E::ONE;
    }
    let mut attempt = 1u64;
    while factor.len() > 2 {
        let alpha = E::new(attempt.wrapping_mul(0x9e3779b97f4a7c15), attempt);
        let part = gcd(factor.clone(), trace(alpha, &factor));
        attempt += 1;
        assert!(attempt < 1000, "trace factorization must make progress");
        if part.len() > 1 && part.len() < factor.len() {
            factor = part;
        }
    }
    factor[0] * factor[1].inv()
}

fn bits(v: E) -> u128 {
    u128::from(v.c0) | u128::from(v.c1) << 64
}

fn linear(columns: &[u128], mut value: u128) -> u128 {
    let mut result = 0;
    while value != 0 {
        result ^= columns[value.trailing_zeros() as usize];
        value &= value - 1;
    }
    result
}

fn inverse(columns: &[u128]) -> Vec<u128> {
    let mut basis = [(0u128, 0u128); 128];
    for (i, &col) in columns.iter().enumerate() {
        let (mut value, mut source) = (col, 1u128 << i);
        while value != 0 {
            let pivot = value.ilog2() as usize;
            if basis[pivot].0 == 0 {
                basis[pivot] = (value, source);
                break;
            }
            value ^= basis[pivot].0;
            source ^= basis[pivot].1;
        }
        assert!(value != 0, "map has full rank");
    }
    (0..128)
        .map(|i| {
            let (mut value, mut source) = (1u128 << i, 0);
            while value != 0 {
                let pivot = value.ilog2() as usize;
                value ^= basis[pivot].0;
                source ^= basis[pivot].1;
            }
            source
        })
        .collect()
}

fn faest_mul(mut a: u128, mut b: u128) -> u128 {
    let mut out = 0;
    while b != 0 {
        if b & 1 != 0 {
            out ^= a;
        }
        let high = a >> 127;
        a <<= 1;
        if high != 0 {
            a ^= 0x87;
        }
        b >>= 1;
    }
    out
}

fn check(columns: &[u128], inverse: &[u128]) {
    for (bit, &column) in columns.iter().enumerate() {
        assert_eq!(linear(inverse, column), 1u128 << bit);
    }
    let mut state = 0x76aacf103515916287132484887afb27u128;
    for _ in 0..1000 {
        state ^= state << 13;
        state ^= state >> 7;
        state ^= state << 17;
        let a = state;
        state ^= state << 13;
        state ^= state >> 7;
        state ^= state << 17;
        let b = state;
        let x = linear(columns, a);
        let y = linear(columns, b);
        let product = E::new(x as u64, (x >> 64) as u64) * E::new(y as u64, (y >> 64) as u64);
        assert_eq!(linear(columns, faest_mul(a, b)), bits(product));
    }
}

fn main() {
    let r = root();
    assert_eq!(r.pow(128) + r.pow(7) + r.pow(2) + r + E::ONE, E::ZERO);
    let columns: Vec<u128> = (0..128).map(|i| bits(r.pow(i))).collect();
    let inverse = inverse(&columns);
    check(&columns, &inverse);
    let result = serde_json::json!({"root":bits(r).to_string(),
        "source_modulus":"x^128+x^7+x^2+x+1", "target":"K[y]/(y^2+xy+1)",
        "product_checks":1000, "basis_checks":128,
        "columns":columns.iter().map(u128::to_string).collect::<Vec<_>>(),
        "inverse":inverse.iter().map(u128::to_string).collect::<Vec<_>>()});
    println!("{result}");
}
