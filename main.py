"""Factor up to 128 integers below 2^62.

Reads the test from $MAKEFUN_INPUT_DIR (default /input), one <id>.in file,
and writes the prime factors of every number, one line each, in
non-decreasing order to $MAKEFUN_OUTPUT_DIR (default /output)/<id>.out.

Method: trial division by the primes below 1000, a deterministic
Miller-Rabin test, square/cube checks, then Pollard's rho with Brent's
cycle search for what is left.
"""
import os
from math import gcd, isqrt

# primes below 1000
SMALL = [p for p in range(2, 1000) if all(p % d for d in range(2, isqrt(p) + 1))]
SMALL_LIMIT_SQ = 1000 * 1000


def is_prime(n):
    """Deterministic for every n < 2^64 (n > 1000, no factor below 1000)."""
    if n < SMALL_LIMIT_SQ:
        return True
    if n < 4759123141:
        bases = (2, 7, 61)
    elif n < 1122004669633:
        bases = (2, 13, 23, 1662803)
    else:
        bases = (2, 325, 9375, 28178, 450775, 9780504, 1795265022)
    d = n - 1
    s = 0
    while not d & 1:
        d >>= 1
        s += 1
    nm1 = n - 1
    for a in bases:
        a %= n
        if a == 0:
            continue
        x = pow(a, d, n)
        if x == 1 or x == nm1:
            continue
        for _ in range(s - 1):
            x = x * x % n
            if x == nm1:
                break
        else:
            return False
    return True


def rho(n):
    """Return a non-trivial factor of the odd composite n (Brent)."""
    c = 1
    while True:
        y = 2
        m = 128
        g = r = q = 1
        x = ys = y
        while g == 1:
            x = y
            for _ in range(r):
                y = (y * y + c) % n
            k = 0
            while k < r and g == 1:
                ys = y
                for _ in range(min(m, r - k)):
                    y = (y * y + c) % n
                    q = q * (x - y) % n
                g = gcd(q, n)
                k += m
            r <<= 1
        if g == n:
            g = 1
            while g == 1:
                ys = (ys * ys + c) % n
                g = gcd(x - ys, n)
        if g != n:
            return g
        c += 1


def factor_big(n, out):
    """n > 10^6 with no factor below 1000: append its prime factors."""
    stack = [n]
    while stack:
        m = stack.pop()
        if is_prime(m):
            out.append(m)
            continue
        r = isqrt(m)
        if r * r == m:
            stack.append(r)
            stack.append(r)
            continue
        c = round(m ** (1.0 / 3.0))
        for t in (c - 1, c, c + 1):
            if t * t * t == m:
                stack.append(t)
                stack.append(t)
                stack.append(t)
                break
        else:
            d = rho(m)
            stack.append(d)
            stack.append(m // d)


PRIMORIAL = 1
for _p in SMALL:
    PRIMORIAL *= _p


def factorize(n):
    out = []
    if gcd(n, PRIMORIAL) != 1:
        for p in SMALL:
            if p * p > n:
                break
            if n % p == 0:
                n //= p
                out.append(p)
                while n % p == 0:
                    n //= p
                    out.append(p)
    if n > 1:
        if n < SMALL_LIMIT_SQ:
            out.append(n)
        else:
            factor_big(n, out)
    out.sort()
    return out


def solve(text):
    lines = text.split()
    cnt = int(lines[0])
    res = []
    for tok in lines[1:cnt + 1]:
        res.append(' '.join(map(str, factorize(int(tok)))))
    return '\n'.join(res) + '\n'


def main():
    ind = os.environ.get('MAKEFUN_INPUT_DIR') or '/input'
    outd = os.environ.get('MAKEFUN_OUTPUT_DIR') or '/output'
    for name in os.listdir(ind):
        if not name.endswith('.in'):
            continue
        with open(os.path.join(ind, name)) as f:
            text = f.read()
        with open(os.path.join(outd, name[:-3] + '.out'), 'w', newline='\n') as f:
            f.write(solve(text))


if __name__ == '__main__':
    main()
