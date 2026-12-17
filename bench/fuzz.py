"""Randomized correctness test of main.solve on many generated lists.

Every answer is checked independently (product, primality of each factor
by a separate Miller-Rabin to 12 bases, order, line count).
Usage: py -3.13 bench/fuzz.py [lists] [seed]
"""
import os
import random
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from gen_cases import TOP, carmichael_chernick, rand_prime, spsp2, PSEUDO  # noqa: E402
from quick import load  # noqa: E402
from run import REPO, verify  # noqa: E402


def draw(rng, pool):
    k = rng.random()
    if k < 0.15:
        return rng.randrange(2, TOP + 1)
    if k < 0.35:
        # 2 to 4 primes of random sizes
        n = 1
        for _ in range(rng.choice((2, 2, 3, 4))):
            bits = rng.randrange(2, 32)
            p = rand_prime(rng, 1 << (bits - 1), 1 << bits) if bits > 2 else rng.choice((2, 3))
            if n * p > TOP:
                break
            n *= p
        return max(n, 2)
    if k < 0.45:
        # a prime power
        bits = rng.randrange(2, 32)
        p = rand_prime(rng, max(2, 1 << (bits - 1)), 1 << bits)
        e = rng.randrange(2, 8)
        while p ** e > TOP:
            e -= 1
        return p ** max(e, 1)
    if k < 0.55:
        # p^2 q with p large
        p = rand_prime(rng, 1 << 20, 1 << 30)
        q = rand_prime(rng, 2, max(3, TOP // (p * p)))
        return p * p * q if p * p * q <= TOP else p * p
    if k < 0.62:
        # two close primes
        p = rand_prime(rng, 1 << 29, 1 << 31)
        q = rand_prime(rng, p + 2, p + (1 << 16))
        return p * q if p * q <= TOP else p
    if k < 0.70:
        return rng.choice([n for n in PSEUDO if 2 <= n <= TOP])
    if k < 0.74:
        return carmichael_chernick(rng)
    if k < 0.78:
        return spsp2(rng)
    if k < 0.92 and pool:
        # shares a large prime with other numbers of the list
        a, b = rng.sample(pool, 2) if len(pool) > 1 else (pool[0], pool[0])
        n = a * b
        if n <= TOP:
            return n
        return a
    return rand_prime(rng, 2, TOP)


def main():
    lists = int(sys.argv[1]) if len(sys.argv) > 1 else 200
    seed = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    rng = random.Random(seed)
    mod = load(os.path.join(REPO, 'main.py'))
    tmp = tempfile.mkdtemp(prefix='mf-fuzz-')
    bad = 0
    for i in range(lists):
        pool = [rand_prime(rng, 1 << 20, 1 << 31) for _ in range(rng.randrange(1, 6))]
        n = 1 if rng.random() < 0.03 else rng.randrange(1, 129)
        nums = [draw(rng, pool) for _ in range(n)]
        if rng.random() < 0.2:
            nums += nums[:rng.randrange(0, 4)]
            nums = nums[:128]
        text = '%d\n%s\n' % (len(nums), '\n'.join(map(str, nums)))
        path = os.path.join(tmp, 'f%d.in' % i)
        with open(path, 'w') as f:
            f.write(text)
        err = verify(path, mod.solve(text))
        if err:
            bad += 1
            print('list %d (seed %d): %s' % (i, seed, err))
    print('%d lists, %d bad' % (lists, bad))
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
