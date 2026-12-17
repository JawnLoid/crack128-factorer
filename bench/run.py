"""Run main.py the way the grader does, check every answer, time every case.

The grader runs `python3 -P -s main.py`, reading /input/<id>.in and writing
/output/<id>.out.  Here each case gets its own temporary input and output
folder, handed over as MAKEFUN_INPUT_DIR / MAKEFUN_OUTPUT_DIR (as the kit's
grade-local does), so main.py itself is unchanged.

Usage: py -3.13 bench/run.py [--repeat N] [--main path] [case.in | dir ...]
Defaults: the kit's examples and bench/cases/real (bench/cases/stress on request).
"""
import os
import shutil
import statistics
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
KIT = os.path.join(os.path.dirname(REPO), 'u-bryanphan-crack-128-big-numbers-fastest-python-7c7273eb-kit')
sys.path.insert(0, HERE)
from gen_cases import is_prime_ref  # noqa: E402

CAP = 0.75


# Runs main.py as __main__ inside a timed wrapper: prints the seconds the
# program's own work took (start-up excluded), wall and CPU.
WRAP = (
    "import sys, time, runpy\n"
    "t0 = time.perf_counter(); c0 = time.process_time()\n"
    "sys.argv = [sys.argv[1]]\n"
    "runpy.run_path(sys.argv[0], run_name='__main__')\n"
    "sys.stderr.write('WORK %.6f %.6f\\n' % (time.perf_counter() - t0, time.process_time() - c0))\n"
)


def work_time(main, case_path):
    """(wall, cpu) seconds main.py spends after start-up, on one case."""
    tin = tempfile.mkdtemp(prefix='mf-in-')
    tout = tempfile.mkdtemp(prefix='mf-out-')
    try:
        name = os.path.basename(case_path)
        shutil.copy(case_path, os.path.join(tin, name))
        env = dict(os.environ, MAKEFUN_INPUT_DIR=tin, MAKEFUN_OUTPUT_DIR=tout)
        r = subprocess.run([sys.executable, '-P', '-s', '-c', WRAP, main], env=env, cwd=tout,
                           stdin=subprocess.DEVNULL, capture_output=True, text=True)
        for line in r.stderr.splitlines():
            if line.startswith('WORK '):
                w, c = line.split()[1:]
                return float(w), float(c)
        return float('nan'), float('nan')
    finally:
        shutil.rmtree(tin, ignore_errors=True)
        shutil.rmtree(tout, ignore_errors=True)


def run_once(main, case_path):
    tin = tempfile.mkdtemp(prefix='mf-in-')
    tout = tempfile.mkdtemp(prefix='mf-out-')
    try:
        name = os.path.basename(case_path)
        shutil.copy(case_path, os.path.join(tin, name))
        env = dict(os.environ, MAKEFUN_INPUT_DIR=tin, MAKEFUN_OUTPUT_DIR=tout)
        t0 = time.perf_counter()
        proc = subprocess.Popen([sys.executable, '-P', '-s', main], env=env, cwd=tout,
                                stdin=subprocess.DEVNULL)
        proc.wait()
        wall = time.perf_counter() - t0
        outp = os.path.join(tout, name[:-3] + '.out')
        out = open(outp, encoding='utf-8').read() if os.path.exists(outp) else None
        return proc.returncode, wall, out
    finally:
        shutil.rmtree(tin, ignore_errors=True)
        shutil.rmtree(tout, ignore_errors=True)


def verify(case_path, out):
    """Return an error string, or None when every line is right."""
    if out is None:
        return 'no output file'
    nums = open(case_path).read().split()
    n = int(nums[0])
    nums = [int(x) for x in nums[1:n + 1]]
    lines = out.split('\n')
    while lines and lines[-1] == '':
        lines.pop()
    if len(lines) != n:
        return 'expected %d lines, got %d' % (n, len(lines))
    for x, line in zip(nums, lines):
        parts = line.split(' ')
        try:
            fs = [int(p) for p in parts]
        except ValueError:
            return 'bad line for %d: %r' % (x, line)
        if any(str(f) != p for f, p in zip(fs, parts)):
            return 'bad format for %d: %r' % (x, line)
        prod = 1
        for f in fs:
            prod *= f
        if prod != x:
            return 'product mismatch for %d: %r' % (x, line)
        if fs != sorted(fs):
            return 'not sorted for %d' % x
        for f in fs:
            if not is_prime_ref(f):
                return 'composite factor %d for %d' % (f, x)
    ref = os.path.join(KIT, 'examples', 'reference', os.path.basename(case_path)[:-3] + '.out')
    if os.path.exists(ref):
        want = [l.rstrip() for l in open(ref).read().split('\n') if l.strip()]
        if want != [l.rstrip() for l in lines]:
            return 'differs from the kit reference'
    return None


def main():
    args = sys.argv[1:]
    repeat = 3
    mainpy = os.path.join(REPO, 'main.py')
    paths = []
    while args:
        a = args.pop(0)
        if a == '--repeat':
            repeat = int(args.pop(0))
        elif a == '--main':
            mainpy = os.path.abspath(args.pop(0))
        else:
            paths.append(a)
    if not paths:
        paths = [os.path.join(KIT, 'examples', 'input'), os.path.join(HERE, 'cases', 'real')]
    cases = []
    for p in paths:
        if os.path.isdir(p):
            cases += sorted(os.path.join(p, f) for f in os.listdir(p) if f.endswith('.in'))
        else:
            cases.append(p)

    nulldir = tempfile.mkdtemp(prefix='mf-null-')
    nullpy = os.path.join(nulldir, 'main.py')
    open(nullpy, 'w').write('')
    nw = [run_once(nullpy, cases[0])[1] for _ in range(max(5, repeat))]
    null_w = statistics.median(nw)
    shutil.rmtree(nulldir, ignore_errors=True)
    print('null entry (start-up only): wall %.1f ms' % (null_w * 1e3))
    print('%-14s %9s %9s %9s %9s  %s' % ('case', 'wall', 'maxwall', 'work', 'work cpu', 'verdict'))
    tot_w = tot_c = 0.0
    bad = 0
    for case in cases:
        walls, works, wcpus = [], [], []
        verdict = 'ok'
        for _ in range(repeat):
            rc, w, out = run_once(mainpy, case)
            walls.append(w)
            if rc != 0:
                verdict = 'exit %d' % rc
            else:
                err = verify(case, out)
                if err:
                    verdict = err
            ww, wc = work_time(mainpy, case)
            works.append(ww)
            wcpus.append(wc)
        if max(walls) > CAP:
            verdict += ' OVER CAP'
        if verdict != 'ok':
            bad += 1
        mw, mc = min(works), statistics.median(wcpus)
        tot_w += mw
        tot_c += mc
        print('%-14s %8.1fm %8.1fm %8.2fm %8.1fm  %s' % (
            os.path.basename(case)[:-3][:14], statistics.median(walls) * 1e3, max(walls) * 1e3,
            mw * 1e3, mc * 1e3, verdict))
    print('total work (best of %d): %.1f ms wall, %.1f ms cpu over %d cases; %d bad' % (
        repeat, tot_w * 1e3, tot_c * 1e3, len(cases), bad))
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
