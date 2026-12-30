"""Bisect, or A/B-test, the ESP32-S3 wlan0 TCP TX rate across NuttX commits.

    python scripts/kernel/esp32s3-tcp-bisect.py COM7 bisect GOOD BAD [--resume]
    python scripts/kernel/esp32s3-tcp-bisect.py COM7 ab REV[:OPT=VAL,...] ...

No WireGuard is involved: each step builds build-esp32s3-plain.sh
(esp32s3-devkit:wifi + iperf + CPU load) in the build container, flashes
the board, waits for Wi-Fi, and counts on the PC what the board's iperf
client sends over TCP for 20 s (the Sink of verify-esp32s3-perf.py).

The container needs partial clones of both trees, created once:

    git clone --filter=blob:none https://github.com/apache/nuttx.git      /opt/bisrc/nuttx
    git clone --filter=blob:none https://github.com/apache/nuttx-apps.git /opt/bisrc/apps
    docker cp scripts/kernel/build-esp32s3-plain.sh <container>:/tmp/

For each NuttX commit the apps commit is the last one on apps master
before it.  The board must already have Wi-Fi saved (wapi.conf on flash);
no credentials pass through this script.

bisect: GOOD is measured first and must be fast.  A step is "good" when
the mean of its runs is at least --threshold Mbit/s; a step that cannot
be measured (build fails, console stuck) is skipped.
ab: each REV (optionally with Kconfig values, e.g.
cc6d5de3c5:NET_SEND_BUFSIZE=16384) is measured --runs times.

Logs and results go to output/bisect-tcp/.
"""
import argparse
import importlib.util
import json
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
spec = importlib.util.spec_from_file_location(
    'vp', os.path.join(HERE, 'verify-esp32s3-perf.py'))
vp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(vp)

OUT = os.path.join(ROOT, 'output', 'bisect-tcp')
IMG = os.path.join(ROOT, 'output', 'bisect', 'nuttx.bin')
ENV = dict(os.environ, MSYS_NO_PATHCONV='1')


class Bench:
    def __init__(self, a):
        self.a = a
        self.sink = vp.Sink()
        os.makedirs(OUT, exist_ok=True)
        self.log = open(os.path.join(OUT, a.mode + '.log'), 'a', encoding='utf-8')

    def note(self, s):
        print(s, flush=True)
        self.log.write(s + '\n')
        self.log.flush()

    def dx(self, cmd, timeout=1500):
        r = subprocess.run(['docker', 'exec', self.a.container, 'bash', '-c', cmd],
                           capture_output=True, text=True, env=ENV, timeout=timeout)
        return r.returncode, r.stdout + r.stderr

    def build(self, rev, extra=''):
        rc, o = self.dx(
            'cd /opt/bisrc/nuttx && git checkout -q -f %s && '
            'd=$(git log -1 --format=%%cI HEAD) && '
            'a=$(git -C /opt/bisrc/apps rev-list -1 --before="$d" origin/master) && '
            'EXTRA="%s" bash /tmp/build-esp32s3-plain.sh bisect %s $a bis'
            % (rev, extra, rev))
        cfg = [l for l in o.splitlines() if l.startswith(('CONFIG_', 'nuttx '))]
        self.note('build %s [%s] rc=%d %s' % (rev, extra, rc, ' | '.join(cfg)))
        return rc == 0

    def flash(self):
        r = subprocess.run([sys.executable, '-m', 'esptool', '-c', 'esp32s3',
                            '-p', self.a.port, '-b', '460800', 'write_flash',
                            '-fs', 'detect', '-fm', 'dio', '-ff', '40m',
                            '0x0000', IMG], capture_output=True, text=True)
        return 'Hash of data verified' in r.stdout

    def runs(self, n, early_stop):
        time.sleep(35)                      # boot + Wi-Fi + DHCP
        con = vp.Console(self.a.port)
        con.cmd('', wait=1)
        lan = vp.board_addr(con, 'wlan0')
        if not lan:
            time.sleep(20)
            lan = vp.board_addr(con, 'wlan0')
        pc = self.a.pc_lan or self.guess_pc(lan)
        rates = []
        for _ in range(n + 1):              # one spare for a late first run
            if lan is None or len([r for r, _ in rates if r]) >= n:
                break
            self.sink.reset(lan)
            con.cmd('iperf -c %s -B %s -t 20 &' % (pc, lan), wait=1,
                    until_prompt=False)
            time.sleep(10)
            cpu = vp.cpuload(con)
            time.sleep(18)
            rates.append((self.sink.rate(), cpu))
            ps = con.cmd('ps', wait=2)
            for pid in re.findall(r'^\s*\d+\s+(\d+)\s+\d+\s+\d+\s+\S+\s+Task.*iperf',
                                  ps, re.M):
                con.cmd('iperf -a %s' % pid, wait=2)
            time.sleep(3)
            vals = [r for r, _ in rates if r]
            if early_stop and len(vals) >= 2 and (
                    min(vals) >= self.a.threshold + 0.2 or
                    max(vals) <= self.a.threshold - 0.2):
                break
        con.s.close()
        return rates

    @staticmethod
    def guess_pc(lan):
        prefix = lan.rsplit('.', 1)[0] + '.'
        out = vp.sh(['ipconfig']).stdout
        c = [x for x in re.findall(r'IPv4[^:]*:\s*([\d.]+)', out) if x.startswith(prefix)]
        if not c:
            sys.exit('Cannot find the PC address on %s0/24; pass --pc-lan.' % prefix)
        return c[0]

    def measure(self, rev, extra='', n=4, early_stop=True):
        for attempt in (1, 2):
            try:
                if not self.build(rev, extra):
                    return None
                if not self.flash():
                    self.note('%s flash failed' % rev)
                    return None
                rates = self.runs(n, early_stop)
                self.note('%s [%s] rates %s' % (rev, extra, rates))
                return rates
            except Exception as e:          # stuck console: reset and retry once
                self.note('%s attempt %d exception %r' % (rev, attempt, e))
                subprocess.run([sys.executable, '-m', 'esptool', '-c', 'esp32s3',
                                '-p', self.a.port, '--after', 'hard_reset', 'chip_id'],
                               capture_output=True)
                time.sleep(5)
        return None

    def verdict(self, rates):
        vals = [r for r, _ in rates or [] if r]
        if not vals:
            return None
        return 'good' if sum(vals) / len(vals) >= self.a.threshold else 'bad'


def bisect(b, a):
    if not a.resume:
        rc, o = b.dx('cd /opt/bisrc/nuttx && git bisect reset -q 2>/dev/null; '
                     'git bisect start %s %s >/dev/null && git rev-parse --short HEAD'
                     % (a.bad, a.good))
        b.note('start ' + o.strip())
        v = b.verdict(b.measure(a.good))
        b.note('endpoint %s -> %s' % (a.good, v))
        if v != 'good':
            sys.exit('GOOD is not fast; nothing to bisect.')
    while True:
        rc, c = b.dx('git -C /opt/bisrc/nuttx bisect next >/dev/null 2>&1; '
                     'git -C /opt/bisrc/nuttx rev-parse --short HEAD')
        c = c.strip()
        v = b.verdict(b.measure(c))
        rc, o = b.dx('cd /opt/bisrc/nuttx && git checkout -q -f %s && git bisect %s %s'
                     % (c, v or 'skip', c))
        b.note('%s -> %s: %s' % (c, v, (o.strip().splitlines() or [''])[0]))
        if 'is the first bad commit' in o or 'only skipped commits' in o:
            rc, o = b.dx('cd /opt/bisrc/nuttx && git bisect log | tail -3; '
                         'git show --stat --format="%H%n%an %ad%n%s%n%n%b" '
                         'refs/bisect/bad | head -60')
            b.note(o)
            break
    b.note('BISECT_DONE')


def ab(b, a):
    res = []
    for spec_ in a.revs:
        rev, _, opts = spec_.partition(':')
        extra = opts.replace(',', ' ')
        rates = b.measure(rev, extra, n=a.runs, early_stop=False)
        b.note('RESULT %s [%s] %s' % (rev, extra, rates))
        res.append({'nuttx': rev, 'extra': extra,
                    'runs': [{'mbit_s': r, 'cpu_pct': c} for r, c in rates or []]})
    path = os.path.join(OUT, 'ab-%s.json' % time.strftime('%Y%m%d-%H%M%S'))
    json.dump(res, open(path, 'w'), indent=1)
    b.note('AB_DONE ' + path)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('port')
    ap.add_argument('--container', default='wgxt')
    ap.add_argument('--pc-lan', default=None, help='PC address on the board LAN')
    ap.add_argument('--threshold', type=float, default=2.6,
                    help='Mbit/s: a bisect step at or above this mean is good')
    sp = ap.add_subparsers(dest='mode', required=True)
    p = sp.add_parser('bisect')
    p.add_argument('good')
    p.add_argument('bad')
    p.add_argument('--resume', action='store_true')
    p = sp.add_parser('ab')
    p.add_argument('revs', nargs='+')
    p.add_argument('--runs', type=int, default=3)
    a = ap.parse_args()
    b = Bench(a)
    (bisect if a.mode == 'bisect' else ab)(b, a)


if __name__ == '__main__':
    main()
