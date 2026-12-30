"""Long run of the WireGuard tunnel on a Spresense + iS110B (GS2200M), next
to the ESP32-S3 soak (Step 4 of #23).

    python scripts/kernel/soak-spresense.py COM9 [--hours 12] [--endpoint IP:PORT]

The Spresense image has no ping or iperf, so the load comes from the PC:
two threads ping the board's tunnel address all the time, one with 32-byte
and one with 1300-byte packets (close to the tunnel MTU). Every --interval
seconds the script reads from the console: uptime (a reboot shows as a
lower value), free, ps (stack high-water marks) and wg show (latest
handshake, byte counts).

The board keeps its peer endpoint and its clock only in RAM in this set-up:
at the start and after a reboot the script sets the clock from the PC and,
with --endpoint, the peer's endpoint (the peer key is read from wg show).

The port is opened with DTR and RTS low so that opening it does not reset
the board; it stays open for the whole run.

Output: output/soak-spresense-YYYYmmdd-HHMMSS/{samples.csv,events.csv,
ping.csv,console.log,summary.json}.
"""
import argparse
import csv
import datetime
import json
import os
import re
import subprocess
import threading
import time

import serial

SECRET = re.compile(r'(?i)(private[ _-]?key|preshared[ _-]?key)\s*[:=]?\s*\S+')
# ps shows the gs2200m daemon's arguments: the Wi-Fi SSID and passphrase.
WIFI_ARGS = re.compile(r'(gs2200m)[ \t]+\S+[ \t]+\S+')
TASKS = ('Idle_Task', 'hpwork', 'lpwork', 'cxd56_pm_task', 'spresense_main',
         'gs2200m', 'wg_rx', 'NTP_daemon', 'telnetd')


def now():
    return datetime.datetime.now().isoformat(timespec='seconds')


class Run:
    def __init__(self, a):
        self.a = a
        self.dir = os.path.join(a.out, 'soak-spresense-' +
                                datetime.datetime.now().strftime('%Y%m%d-%H%M%S'))
        os.makedirs(self.dir)
        self.lock = threading.Lock()
        self.clog = open(os.path.join(self.dir, 'console.log'), 'a', encoding='utf-8')
        self.cols = (['time', 'elapsed_s', 'uptime_s', 'heap_used', 'heap_free',
                      'heap_maxused', 'heap_nused', 'handshake_age_s', 'handshakes',
                      'wg_rx_bytes', 'wg_tx_bytes'] + ['stack_used_' + t for t in TASKS])
        self.samples = self._csv('samples.csv', self.cols)
        self.events = self._csv('events.csv', ['time', 'elapsed_s', 'event', 'detail'])
        self.pings = self._csv('ping.csv', ['path', 'time', 'sent', 'recv', 'p50_ms', 'max_ms'])
        self.t0 = time.time()
        self.counts = {'reboot': 0, 'console_lost': 0, 'samples': 0}
        self.handshakes = 0
        self.prev_age = self.prev_up = None
        self.stack_max = {}
        self.peer = None
        self.s = serial.Serial()
        self.s.port, self.s.baudrate, self.s.timeout = a.port, 115200, 0.3
        self.s.dtr = self.s.rts = False
        self.s.open()

    def _csv(self, name, header):
        f = open(os.path.join(self.dir, name), 'w', newline='', encoding='utf-8')
        w = csv.writer(f)
        w.writerow(header)
        f.flush()
        return f, w

    def row(self, which, values):
        with self.lock:
            f, w = which
            w.writerow(values)
            f.flush()

    def event(self, ev, detail=''):
        print('%s %s %s' % (now(), ev, detail), flush=True)
        self.row(self.events, [now(), int(time.time() - self.t0), ev, detail])

    def cmd(self, line, wait=3):
        try:
            self.s.reset_input_buffer()
            self.s.write(line.encode() + b'\r\n')
            buf = b''
            t = time.time()
            while time.time() - t < wait:
                buf += self.s.read(4096)
                if buf.rstrip().endswith(b'nsh>') and time.time() - t > 0.5:
                    break
            out = SECRET.sub(r'\1: ***', buf.decode('utf-8', 'replace'))
            out = WIFI_ARGS.sub(r'\1 *** ***', out)
        except Exception as e:
            out = ''
            self.clog.write('[%s] console error %r\n' % (now(), e))
        self.clog.write('\n[%s] >>> %s\n%s' % (now(), line, out))
        self.clog.flush()
        return out

    def pinger(self, name, size):
        while True:
            t0 = now()
            try:
                r = subprocess.run(['ping', '-n', '30', '-l', str(size), '-w', '2000',
                                    self.a.board], capture_output=True, timeout=200)
                out = r.stdout.decode('ascii', 'replace')
            except Exception:
                out = ''
            ts = sorted(int(t) for t in re.findall(r'[=<]\s*(\d+)\s*ms\s+TTL', out))
            self.row(self.pings, [name, t0, 30, len(ts), ts[len(ts) // 2] if ts else '',
                                  ts[-1] if ts else ''])

    def fix_tunnel(self, why):
        stamp = datetime.datetime.now(datetime.timezone.utc).strftime('%b %d %H:%M:%S %Y')
        self.cmd('date -s "%s"' % stamp)
        if self.a.endpoint and self.peer:
            self.cmd('wg set peer %s endpoint %s' % (self.peer, self.a.endpoint))
        self.event('TUNNEL_SET', why)

    def sample(self):
        v = {}
        up = self.cmd('cat /proc/uptime', 2)
        m = re.search(r'^\s*([\d.]+)\s*$', up, re.M)
        if not m:
            self.counts['console_lost'] += 1
            self.event('CONSOLE', 'no answer to cat /proc/uptime')
            return
        u = float(m[1])
        if self.prev_up is not None and u + 5 < self.prev_up:
            self.counts['reboot'] += 1
            self.event('REBOOT', 'uptime %.0f -> %.0f s' % (self.prev_up, u))
            self.prev_age = None
            self.fix_tunnel('after reboot')
        self.prev_up = u
        v['uptime_s'] = u
        m = re.search(r'(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+Umem',
                      self.cmd('free', 2))
        if m:
            g = list(map(int, m.groups()))
            v.update(heap_used=g[1], heap_free=g[2], heap_maxused=g[3], heap_nused=g[5])
        for used, name in re.findall(r'\d{7}\s+(\d{7})\s+[\d.]+%!?\s+(\S+)', self.cmd('ps', 3)):
            if name in TASKS:
                v['stack_used_' + name] = int(used)
                self.stack_max[name] = max(self.stack_max.get(name, 0), int(used))
        wg = self.cmd('wg show', 3)
        m = re.search(r'peer:\s*(\S+=)', wg)
        if m:
            self.peer = m[1]
        m = re.search(r'latest handshake:\s*(.+?) ago', wg)
        if m:
            age = sum(int(n) * {'hour': 3600, 'minute': 60, 'second': 1}[w]
                      for n, w in re.findall(r'(\d+)\s+(hour|minute|second)', m[1]))
            if self.prev_age is not None and age + 5 < self.prev_age + self.a.interval:
                self.handshakes += 1
            self.prev_age = age
            v['handshake_age_s'] = age
        m = re.search(r'transfer:\s*(\d+) B received,\s*(\d+) B sent', wg)
        if m:
            v.update(wg_rx_bytes=int(m[1]), wg_tx_bytes=int(m[2]))
        v.update(time=now(), elapsed_s=int(time.time() - self.t0), handshakes=self.handshakes)
        self.counts['samples'] += 1
        self.row(self.samples, [v.get(c, '') for c in self.cols])

    def summary(self):
        s = dict(self.counts, handshakes=self.handshakes, stack_max=self.stack_max,
                 hours=round((time.time() - self.t0) / 3600, 2), args=vars(self.a))
        json.dump(s, open(os.path.join(self.dir, 'summary.json'), 'w'), indent=1)
        return s

    def main(self):
        uname = next((l.strip() for l in self.cmd('uname -a').splitlines() if 'NuttX' in l), '?')
        self.event('START', '%s; %.1f h' % (uname, self.a.hours))
        self.sample()
        for name, size in (('wg0_32B', 32), ('wg0_1300B', 1300)):
            threading.Thread(target=self.pinger, args=(name, size), daemon=True).start()
        end = self.t0 + self.a.hours * 3600
        while time.time() < end:
            time.sleep(self.a.interval)
            self.sample()
            self.summary()
        s = self.summary()
        self.event('END', json.dumps({k: s[k] for k in ('reboot', 'console_lost',
                                                         'handshakes', 'hours')}))


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('port')
    ap.add_argument('--hours', type=float, default=12)
    ap.add_argument('--interval', type=int, default=300)
    ap.add_argument('--board', default='10.11.0.2', help='board tunnel address')
    ap.add_argument('--endpoint', default=None,
                    help='peer endpoint to set at start and after a reboot (IP:PORT)')
    ap.add_argument('--out', default='output')
    Run(ap.parse_args()).main()


if __name__ == '__main__':
    main()
