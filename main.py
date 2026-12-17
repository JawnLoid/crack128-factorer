"""Factor up to 128 integers below 2^62.

Reads the test from $MAKEFUN_INPUT_DIR (default /input), one <id>.in file,
and writes the prime factors of every number, one line each, in
non-decreasing order to $MAKEFUN_OUTPUT_DIR (default /output)/<id>.out.

Method, per number: trial division by the primes below 1024 (skipped when
a gcd with their product is 1), a deterministic Miller-Rabin test, a
Fermat step (squares and products of two close primes), a cube check, and
a short Pollard-Brent rho.  The composites still unsplit after that (the
ones with two large prime factors) are walked together: one Brent rho
walk modulo the product of all of them, so the interpreter's cost per step
is shared; a member leaves the walk as soon as a gcd shows its factor.
"""
import os
from math import gcd, isqrt


def _primes_below(lim):
    sieve = bytearray([1]) * lim
    sieve[0] = sieve[1] = 0
    for i in range(2, isqrt(lim - 1) + 1):
        if sieve[i]:
            sieve[i * i::i] = bytes(len(range(i * i, lim, i)))
    return [i for i in range(lim) if sieve[i]]


SMALL = _primes_below(1024)
SMALL_SQ = 1024 * 1024
PRIMORIAL = 1
for _p in SMALL:
    PRIMORIAL *= _p

BASES32 = (2, 7, 61)
BASES40 = (2, 13, 23, 1662803)
BASES64 = (2, 325, 9375, 28178, 450775, 9780504, 1795265022)


def is_prime(n):
    """n has no prime factor below 1024. Deterministic for n < 2^64."""
    if n < SMALL_SQ:
        return True
    if n < 4759123141:
        bases = BASES32
    elif n < 1122004669633:
        bases = BASES40
    else:
        bases = BASES64
    nm1 = n - 1
    s = (nm1 & -nm1).bit_length() - 1
    d = nm1 >> s
    for a in bases:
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


def easy_split(m):
    """A factor of the composite m from a square, cube or Fermat step, or 0."""
    a = isqrt(m)
    if a * a == m:
        return a
    for a in range(a + 1, a + 3):
        b2 = a * a - m
        b = isqrt(b2)
        if b * b == b2:
            return a - b
    c = round(m ** (1.0 / 3.0))
    for t in (c - 1, c, c + 1):
        if t * t * t == m:
            return t
    return 0


def rho(n, c, y, r, rmax):
    """Brent's rho on the odd composite n, f(y) = y*y + c, from walk state
    y at the start of a phase of length r, through the phase of length rmax.

    Returns (d, y, r): d a proper factor; or d == 0 with the state at the
    start of the next phase, (y, r), when none showed up; or d == n when the
    walk closed on n itself (try another c).  The reductions mod n are lazy
    (every other step, products every two steps): the walk's residues mod n
    are exactly the plain walk's, so the states stay those of the plain walk.
    """
    q = 1
    while r <= rmax:
        x = y
        if r < 8:
            for _ in range(r):
                y = (y * y + c) % n
            for _ in range(r):
                y = (y * y + c) % n
                q = q * (x - y) % n
            g = gcd(q, n)
            if g != 1:
                return (g if g != n else _backtrack(n, c, x, x, 2 * r)), y, r
            r <<= 1
            continue
        for _ in range(r >> 1):
            t = y * y + c
            y = (t * t + c) % n
        k = 0
        while k < r:
            ys = y
            blk = r - k if r - k < 64 else 64
            for _ in range(blk >> 2):
                t = y * y + c
                y = (t * t + c) % n
                q = q * (x - t) * (x - y) % n
                t = y * y + c
                y = (t * t + c) % n
                q = q * (x - t) * (x - y) % n
            g = gcd(q, n)
            if g != 1:
                return (g if g != n else _backtrack(n, c, x, ys, blk)), y, r
            k += blk
        r <<= 1
    return 0, y, r


def _backtrack(n, c, x, ys, steps):
    """Replay up to steps steps from ys one gcd a step: the first factor."""
    for _ in range(steps):
        ys = (ys * ys + c) % n
        g = gcd(x - ys, n)
        if g != 1:
            return g
    return n


def full_rho(n):
    """A proper factor of the composite n, whatever it takes."""
    c = 1
    while True:
        d = rho(n, c, 2, 1, 1 << 62)[0]
        if d != n:
            return d
        c += 1


def factor_into(m, out):
    """Append the prime factors of m (no prime factor below 1024)."""
    stack = [m]
    while stack:
        m = stack.pop()
        if m < SMALL_SQ or is_prime(m):
            out.append(m)
            continue
        d = easy_split(m) or full_rho(m)
        stack.append(d)
        stack.append(m // d)


R_SOLO = 16      # phases up to this length run one number at a time
GROUP = 5        # numbers walked together in the longer phases
BLOCK = 64       # steps between two gcds


def settle(it, d):
    """Member it = [factors, m, y] split off d: record d's primes and keep
    in it[1] what is left to split (1 when nothing is)."""
    out = it[0]
    m = it[1]
    factor_into(d, out)
    m //= d
    while m > 1 and m % d == 0:
        factor_into(d, out)
        m //= d
    if m > 1 and (m < SMALL_SQ or is_prime(m)):
        out.append(m)
        m = 1
    elif m > 1:
        e = easy_split(m)
        if e:
            factor_into(e, out)
            factor_into(m // e, out)
            m = 1
    it[1] = m


def group_phase(group, r, nxt):
    """Run the rho phase of length r for every member of group together.

    Each member [factors, m, y] holds its walk state (c = 1, seed 2) at
    the start of this phase, the same phase for all, so the states join by
    the Chinese remainder theorem into one walk modulo the product of the
    m's.  Members still unsplit at the end go to nxt with their new state."""
    c = 1
    live = []
    M = 1
    y = 0
    for it in group:
        m = it[1]
        g = gcd(M, m)
        if g != 1:
            # m shares a prime with another member: that is a factor
            if g != m:
                settle(it, g)
            if it[1] > 1:
                factor_into(it[1], it[0])
            continue
        y += M * ((it[2] - y) * pow(M, -1, m) % m)
        M *= m
        live.append(it)
    if len(live) == 1:
        it = live[0]
        m = it[1]
        d, it[2], _ = rho(m, c, it[2], r, r)
        if d:
            if d == m:
                d = full_rho(m)
            settle(it, d)
            if it[1] > 1:
                factor_into(it[1], it[0])
        else:
            nxt.append(it)
        return
    q = 1
    x = y
    for _ in range(r):
        y = (y * y + c) % M
    k = 0
    while k < r and live:
        ys = y
        blk = r - k if r - k < BLOCK else BLOCK
        for _ in range(blk >> 2):
            y = (y * y + c) % M
            z = (y * y + c) % M
            q = q * (x - y) * (x - z) % M
            y = (z * z + c) % M
            z = (y * y + c) % M
            q = q * (x - y) * (x - z) % M
            y = z
        k += blk
        g = gcd(q, M)
        if g == 1:
            continue
        keep = []
        for it in live:
            m = it[1]
            d = gcd(g, m)
            if d == 1:
                keep.append(it)
                continue
            if d == m:
                # every prime of m showed up in this block: replay it
                d = _backtrack(m, c, x % m, ys % m, blk)
                if d == m:
                    d = full_rho(m)
            settle(it, d)
            if it[1] > 1:
                keep.append(it)
        live = keep
        M = 1
        for it in live:
            M *= it[1]
        x %= M
        y %= M
        q %= M
    for it in live:
        it[2] = y % it[1]
        nxt.append(it)


PM1_AT = 4096    # before this rho phase, one Pollard p-1 stage 1 ...
PM1_B1 = 1 << 12  # ... with this bound, on the numbers still unsplit
PM1_GROUP = 6
_pm1_exp = []


def pm1_exponent():
    """The product of the prime powers up to PM1_B1 (made once, on use)."""
    if not _pm1_exp:
        e = 1
        for p in _primes_below(PM1_B1 + 1):
            pk = p
            while pk * p <= PM1_B1:
                pk *= p
            e *= pk
        _pm1_exp.append(e)
    return _pm1_exp[0]


def pm1(live):
    """Pollard p-1 stage 1 on the members of live, a few at a time (one pow
    modulo their product); returns the members it did not split."""
    e = pm1_exponent()
    keep = []
    for i in range(0, len(live), PM1_GROUP):
        group = live[i:i + PM1_GROUP]
        M = 1
        for it in group:
            M *= it[1]
        b = pow(2, e, M) - 1
        for it in group:
            m = it[1]
            d = gcd(b, m)
            if d == 1 or d == m:
                keep.append(it)
                continue
            settle(it, d)
            if it[1] > 1:
                factor_into(it[1], it[0])
    return keep


def walk_all(items):
    """Split every composite of items ([factors, m, y, r] lists: walk state y
    at the start of phase r, all at the same r) phase by phase, regrouping
    the unsplit ones into groups of GROUP before every phase."""
    live = items
    r = items[0][3]
    while live:
        if r == PM1_AT:
            live = pm1(live)
        nxt = []
        for i in range(0, len(live), GROUP):
            group_phase(live[i:i + GROUP], r, nxt)
        live = nxt
        r <<= 1


def solve(text):
    toks = text.split()
    cnt = int(toks[0])
    nums = [int(t) for t in toks[1:cnt + 1]]
    known = {}
    hard = []
    for n in nums:
        if n in known:
            continue
        out = []
        known[n] = out
        g = gcd(n, PRIMORIAL)
        if g != 1:
            for p in SMALL:
                if g % p == 0:
                    n //= p
                    out.append(p)
                    while n % p == 0:
                        n //= p
                        out.append(p)
                    g //= p
                    if g == 1:
                        break
        if n == 1:
            continue
        if n < SMALL_SQ or is_prime(n):
            out.append(n)
            continue
        d = easy_split(n)
        if not d:
            d, y, r = rho(n, 1, 2, 1, R_SOLO)
            if d == n:
                d = full_rho(n)
            if not d:
                hard.append([out, n, y, r])
                continue
        factor_into(d, out)
        factor_into(n // d, out)
    if hard:
        walk_all(hard)
    res = []
    for n in nums:
        f = known[n]
        f.sort()
        res.append(' '.join(map(str, f)))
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
