"""Generate hard local test lists for main.py (seeded, reproducible).

Writes bench/cases/real/<name>.in, lists made like the hidden tests with
the rules' caps on hard numbers, and bench/cases/stress/<name>.in, lists far
harder than the rules allow.  Usage: py -3.13 bench/gen_cases.py
"""
import math
import os
import random

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'cases')
TOP = (1 << 62) - 1


def is_prime_ref(n):
    """Independent check: Miller-Rabin to the first 12 prime bases."""
    if n < 2:
        return False
    for p in (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37):
        if n % p == 0:
            return n == p
    d, s = n - 1, 0
    while d % 2 == 0:
        d //= 2
        s += 1
    for a in (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37):
        x = pow(a, d, n)
        if x in (1, n - 1):
            continue
        for _ in range(s - 1):
            x = x * x % n
            if x == n - 1:
                break
        else:
            return False
    return True


def rand_prime(rng, lo, hi):
    while True:
        p = rng.randrange(lo, hi) | 1
        if is_prime_ref(p):
            return p


def semi(rng, lo_bits, hi_bits):
    """Product of two primes, the smaller of lo_bits..hi_bits, below 2^62."""
    while True:
        p = rand_prime(rng, 1 << lo_bits, 1 << hi_bits)
        q = rand_prime(rng, p, max(p + 2, TOP // p))
        if p * q <= TOP:
            return p * q


def kfactors(rng, k, lo_bits, hi_bits):
    n = 1
    for _ in range(k):
        n *= rand_prime(rng, 1 << lo_bits, 1 << hi_bits)
    return n


PSEUDO = [
    2047, 1373653, 25326001, 3215031751, 2152302898747, 3474749660383,
    341550071728321, 3825123056546413051, 561, 1105, 1729, 2465, 2821,
    6601, 8911, 41041, 825265, 321197185, 5394826801, 232250619601,
    9746347772161, 1436697831295441, 60977817398996785, 7156857700403137441,
    3317044064679887385961981, 4759123141, 1122004669633, 3825123056546413051,
    318665857834031151167461, 75792980677, 21652684502221, 1194649,
    12327121, 4294967297, 3778118040573702001,
]


def carmichael_chernick(rng):
    """(6k+1)(12k+1)(18k+1) with all three prime, below 2^62."""
    while True:
        k = rng.randrange(1, 900000)
        a, b, c = 6 * k + 1, 12 * k + 1, 18 * k + 1
        if a * b * c <= TOP and is_prime_ref(a) and is_prime_ref(b) and is_prime_ref(c):
            return a * b * c


def spsp2(rng):
    """Strong pseudoprimes to base 2 of the form (2m+1)(4m+1)."""
    while True:
        m = rng.randrange(1, 1 << 29)
        p, q = 2 * m + 1, 4 * m + 1
        if not (is_prime_ref(p) and is_prime_ref(q)):
            continue
        n = p * q
        if n > TOP:
            continue
        d, s = n - 1, 0
        while d % 2 == 0:
            d //= 2
            s += 1
        x = pow(2, d, n)
        ok = x in (1, n - 1)
        for _ in range(s - 1):
            if ok:
                break
            x = x * x % n
            ok = x == n - 1
        if ok:
            return n


def kalai(rng, top=TOP):
    """Uniform random integer in [1, top] with its prime factors (Kalai)."""
    while True:
        s = top
        fs = []
        while s > 1:
            s = rng.randrange(1, s + 1)
            if s > 1 and is_prime_ref(s):
                fs.append(s)
        r = 1
        for f in fs:
            r *= f
        if r <= top and rng.random() * top < r:
            return r, sorted(fs)


def next_prime(n):
    while not is_prime_ref(n):
        n += 1
    return n


def logu(rng, lo, hi):
    """Log-uniform integer in [lo, hi)."""
    return int(math.exp(rng.uniform(math.log(lo), math.log(hi))))


def second_largest(fs):
    fs = sorted(fs)
    return fs[-2] if len(fs) > 1 else 0


def product(fs):
    n = 1
    for f in fs:
        n *= f
    return n


class Capped:
    """Collects numbers with known factors, keeping the rules' caps on hard
    numbers: at most 5 whose second-largest prime is above 2^28 and at most
    11 above 2^24."""

    def __init__(self, n28=5, n24=11):
        self.nums = []
        self.n28 = n28
        self.n24 = n24

    def add(self, fs):
        n = product(fs)
        if not 2 <= n <= TOP:
            return False
        s = second_largest(fs)
        if s > 1 << 28:
            if self.n28 == 0 or self.n24 == 0:
                return False
            self.n28 -= 1
            self.n24 -= 1
        elif s > 1 << 24:
            if self.n24 == 0:
                return False
            self.n24 -= 1
        self.nums.append(n)
        return True


def two(rng, lo, hi):
    """Two primes: the smaller in [lo, hi), the larger above it, product <= TOP."""
    p = rand_prime(rng, lo, hi)
    return [p, rand_prime(rng, p, max(p + 2, TOP // p))]


def realistic(rng, kind, count):
    """A list like one of the hidden tests, by its description in the rules."""
    cp = Capped()
    tries = 0
    while len(cp.nums) < count and tries < 100000:
        tries += 1
        r = rng.random()
        small34 = [rand_prime(rng, 1 << 12, 1 << 20) for _ in range(rng.choice((3, 4)))]
        if kind == 'smallxlarge':
            if r < 0.7:
                p = next_prime(logu(rng, 1000, 10 ** 9))
                cp.add([p, rand_prime(rng, max(p + 2, 1 << 20), max(p + 4, (1 << 20) + 2, TOP // p))])
            elif r < 0.9:
                cp.add(small34)
            else:
                a = rand_prime(rng, 1 << 16, 1 << 20)
                b = rand_prime(rng, a, 1 << 22)
                cp.add([a, b, rand_prime(rng, 1 << 20, max((1 << 20) + 2, TOP // (a * b)))])
        elif kind == 'full':
            if r < 0.35:
                cp.add(kalai(rng)[1])
            elif r < 0.5:
                cp.add([rand_prime(rng, 2, TOP)])
            elif r < 0.65:
                fs = []
                while product(fs) * 31 <= TOP and rng.random() > 0.08:
                    fs.append(rng.choice((2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31)))
                cp.add(fs or [2])
            elif r < 0.8:
                cp.add(two(rng, 1000, 100000))
            elif r < 0.95:
                cp.add(small34)
            else:
                cp.add(two(rng, 1 << 26, 1 << 31))
        elif kind == 'mid':
            if r < 0.6:
                cp.add(two(rng, 1 << 19, 1 << 28))
            else:
                cp.add(small34)
        elif kind == 'uniform':
            cp.add(kalai(rng)[1])
        elif kind == 'hardest':
            # every hard number the caps allow, near 2^31 / 2^28, then uniform
            if cp.n28 > 0:
                cp.add(two(rng, 1 << 30, 1 << 31))
            elif cp.n24 > 0:
                cp.add(two(rng, 1 << 27, 1 << 28))
            else:
                cp.add(kalai(rng)[1])
    rng.shuffle(cp.nums)
    return cp.nums


def write(name, nums, folder=None):
    nums = [n for n in nums if 2 <= n <= TOP]
    assert 1 <= len(nums) <= 128, (name, len(nums))
    folder = folder or os.path.join(OUT, 'stress')
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, name + '.in'), 'w', newline='\n') as f:
        f.write('%d\n' % len(nums))
        for n in nums:
            f.write('%d\n' % n)


def main():
    os.makedirs(OUT, exist_ok=True)
    rng = random.Random(20261217)
    real = os.path.join(OUT, 'real')
    for i in range(3):
        write('hardest%d' % i, realistic(rng, 'hardest', 128), real)
        write('full%d' % i, realistic(rng, 'full', 128), real)
        write('sxl%d' % i, realistic(rng, 'smallxlarge', rng.randrange(40, 129)), real)
        write('mid%d' % i, realistic(rng, 'mid', rng.randrange(30, 111)), real)
        write('unif%d' % i, realistic(rng, 'uniform', rng.randrange(64, 129)), real)
    # worst case far beyond the rules: 128 balanced semiprimes near 2^31
    write('semi31x128', [semi(rng, 30, 31) for _ in range(128)])
    # 32 balanced semiprimes (still well beyond the rules' "about 5")
    write('semi31x32', [semi(rng, 30, 31) for _ in range(32)])
    # what the rules allow: ~5 above 2^28, ~6 more above 2^24, rest mixed
    for t in range(4):
        nums = [semi(rng, 28, 31) for _ in range(5)]
        nums += [semi(rng, 24, 28) for _ in range(6)]
        nums += [rng.randrange(2, TOP) for _ in range(40)]
        nums += [rand_prime(rng, 1000, 10 ** 9) * rand_prime(rng, 10 ** 9, 10 ** 9 * 4) for _ in range(30)]
        nums += [kfactors(rng, 3, 12, 20) for _ in range(20)]
        nums += [rand_prime(rng, 2, TOP) for _ in range(20)]
        nums += [carmichael_chernick(rng) for _ in range(3)]
        nums = nums[:128]
        rng.shuffle(nums)
        write('mixed%d' % t, nums)
    # prime powers
    nums = []
    for _ in range(20):
        p = rand_prime(rng, 1 << 20, 1 << 31)
        nums.append(p * p)
    nums.append(rand_prime(rng, 1 << 30, 1 << 31) ** 2)
    for _ in range(20):
        p = rand_prime(rng, 1000, 1 << 20)
        nums.append(p ** 3)
    for p in (2, 3, 5, 7, 11, 13, 1009, 65537):
        e = 1
        while p ** (e + 1) <= TOP:
            e += 1
        nums.append(p ** e)
        nums.append(p ** (e // 2 + 1))
    for _ in range(40):
        p = rand_prime(rng, 1000, 1 << 25)
        q = rand_prime(rng, 3, max(5, TOP // (p * p)))
        nums.append(p * p * q)
    write('primepow', nums[:128])
    # near the top
    nums = [TOP, (1 << 62) - 57, (1 << 61) - 1]
    for _ in range(60):
        nums.append(rand_prime(rng, TOP - (1 << 40), TOP))
    for _ in range(40):
        nums.append(rng.randrange(TOP - (1 << 40), TOP))
    for _ in range(5):
        nums.append(semi(rng, 30, 31))
    write('top', nums[:128])
    # pseudoprimes
    nums = [n for n in PSEUDO if 2 <= n <= TOP]
    nums += [carmichael_chernick(rng) for _ in range(30)]
    nums += [spsp2(rng) for _ in range(40)]
    nums += [rand_prime(rng, 2, TOP) for _ in range(20)]
    write('pseudo', nums[:128])
    # uniform
    write('uniform', [rng.randrange(2, TOP + 1) for _ in range(128)])
    # small
    write('small', [2, 3, 4] + [rng.randrange(2, 10 ** 6) for _ in range(100)] + [rng.randrange(2, TOP) for _ in range(25)])
    # smooth
    nums = [1 << 61, 3 ** 39]
    sp = [2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47]
    while len(nums) < 120:
        n = 1
        while True:
            p = rng.choice(sp)
            if n * p > TOP:
                break
            n *= p
            if rng.random() < 0.05:
                break
        if n > 1:
            nums.append(n)
    nums += [semi(rng, 28, 31) for _ in range(5)]
    write('smooth', nums[:128])
    # one number
    write('one', [semi(rng, 30, 31)])


if __name__ == '__main__':
    main()
