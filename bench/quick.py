"""In-process timing of solve() on case files, with every answer checked.

Faster to iterate with than run.py (no process start per case).
Usage: py -3.13 bench/quick.py [--main path] [--repeat N] [case.in | dir ...]
Defaults: the kit's examples, bench/cases/real and bench/cases/stress.
"""
import importlib.util
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from run import KIT, REPO, verify  # noqa: E402


def load(path):
    spec = importlib.util.spec_from_file_location('entry', path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main():
    args = sys.argv[1:]
    mainpy = os.path.join(REPO, 'main.py')
    repeat = 3
    paths = []
    while args:
        a = args.pop(0)
        if a == '--main':
            mainpy = args.pop(0)
        elif a == '--repeat':
            repeat = int(args.pop(0))
        else:
            paths.append(a)
    if not paths:
        paths = [os.path.join(KIT, 'examples', 'input'), os.path.join(HERE, 'cases', 'real'),
                 os.path.join(HERE, 'cases', 'stress')]
    cases = []
    for p in paths:
        if os.path.isdir(p):
            cases += sorted(os.path.join(p, f) for f in os.listdir(p) if f.endswith('.in'))
        else:
            cases.append(p)
    mod = load(mainpy)
    total = 0.0
    real = 0.0
    bad = 0
    for case in cases:
        text = open(case).read()
        best = 1e9
        out = None
        for _ in range(repeat):
            t = time.perf_counter()
            out = mod.solve(text)
            best = min(best, time.perf_counter() - t)
        err = verify(case, out)
        if err:
            bad += 1
        total += best
        if os.sep + 'real' + os.sep in case or os.sep + 'input' + os.sep in case:
            real += best
        print('%-40s %8.2f ms  %s' % (os.path.relpath(case, os.path.dirname(KIT))[-40:], best * 1e3, err or 'ok'))
    print('total %.1f ms (examples + real: %.1f ms); %d bad' % (total * 1e3, real * 1e3, bad))
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
