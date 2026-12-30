"""Long run of the in-kernel WireGuard driver on an ESP32-S3 (Step 4 of #23).

    python scripts/kernel/soak-esp32s3.py COM7 [--hours 12] [--cycle 900]

The board runs an image from build-esp32s3-kwg-perf.sh with the tunnel up
(the same set-up as verify-esp32s3-perf.py). For --hours, every --cycle
seconds the script puts load on wg0:

    0-180 s    TCP board -> PC (board iperf client, PC byte counter)
    180-300 s  TCP PC -> board (board iperf server)
    300-360 s  UDP PC -> board at --udp-mbit (stresses decrypt / RX)
    rest       idle: only pings and the tunnel keepalive

Two threads ping the board from the PC all the time, once a second, over
wg0 and over wlan0, so a stop can be told apart from a Wi-Fi drop. Every
--interval seconds the script reads from the console:

    free               heap used / free / high-water / live allocations
    /proc/mempool      the IOB pool (g_iob1) and TCP write buffers
    ps                 stack high-water mark of each task (STACK_COLORATION)
    wg show            latest handshake (a new one = a rekey) and byte counts
    ifconfig wg0       driver counters (NETDEV_STATISTICS)
    /proc/uptime       a value lower than before = the board rebooted

The console is kept open and logged in full, so an assertion or panic
printed by the board is in console.log. (On ESP32-S3 with the console on
USB-Serial/JTAG this needs arch/xtensa/esp32s3 low-level output on that
console; without it up_putc() prints nothing and a crash is silent.)

If the console stops answering, the script records a HANG with what the
two ping threads saw, waits, then resets the board (esptool hard reset),
sets the clock if the tunnel does not come back, and goes on. The count of
hangs and reboots is the main result, together with the resource series.

Output: output/soak-YYYYmmdd-HHMMSS/{samples.csv,events.csv,ping.csv,
console.log,summary.json}. Rows are flushed as they are written, so an
interrupted run keeps its data. No key or Wi-Fi credential is printed:
the console filter of verify-esp32s3-perf.py applies, and peer lines of
wg show are not stored.
"""
import argparse
import csv
import datetime
import importlib.util
import json
import os
import re
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location(
    'vp', os.path.join(HERE, 'verify-esp32s3-perf.py'))
vp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(vp)

TASKS = ('Idle_Task', 'lpwork', 'hpwork', 'esp_timer', 'wifi', 'init_main',
         'netdev-wlan0', 'NTP_daemon', 'wg_rx', 'telnetd', 'iperf')


def now():
    return datetime.datetime.now().isoformat(timespec='seconds')


class Pinger(threading.Thread):
    """ping -n 30 in a loop; one ping.csv row per batch."""

    def __init__(self, name, host, sink):
        super().__init__(daemon=True)
        self.name_, self.host, self.sink = name, host, sink
        self.last_ok = time.time()
        self.recent = []                    # (time, sent, recv) of last batches

    def run(self):
        while True:
            t0 = now()
            try:
                r = subprocess.run(['ping', '-n', '30', '-w', '1000', self.host],
                                   capture_output=True, timeout=120)
                out = r.stdout.decode('ascii', 'replace')
            except Exception as e:          # keep pinging whatever happens
                out = ''
            times = [int(t) for t in re.findall(r'[=<]\s*(\d+)\s*ms\s+TTL', out)]
            if times:
                self.last_ok = time.time()
            self.recent = (self.recent + [(t0, 30, len(times))])[-10:]
            ts = sorted(times)
            self.sink(self.name_, t0, 30, len(times),
                      ts[len(ts) // 2] if ts else '', ts[-1] if ts else '')


class Soak:
    def __init__(self, a):
        self.a = a
        stamp = datetime.datetime.now().strftime('%Y%m%d-%H%M%S')
        self.dir = os.path.join(a.out, 'soak-' + stamp)
        os.makedirs(self.dir)
        self.lock = threading.Lock()
        self.clog = open(os.path.join(self.dir, 'console.log'), 'a', encoding='utf-8')
        self.samples = self._csv('samples.csv', [
            'time', 'elapsed_s', 'uptime_s', 'phase',
            'heap_used', 'heap_free', 'heap_maxused', 'heap_nused', 'heap_maxfree',
            'iob_nused', 'iob_nfree', 'iob_nwaiter', 'wrb_nused',
            'handshake_age_s', 'handshakes', 'wg_rx_bytes', 'wg_tx_bytes',
            'wg0_rx_dropped', 'wg0_tx_errors', 'wg0_total_errors', 'cpu_busy_pct']
            + ['stack_used_' + t for t in TASKS])
        self.events = self._csv('events.csv', ['time', 'elapsed_s', 'event', 'detail'])
        self.pings = self._csv('ping.csv', ['path', 'time', 'sent', 'recv', 'p50_ms', 'max_ms'])
        self.t0 = time.time()
        self.handshakes = 0
        self.prev_age = None
        self.prev_uptime = None
        self.counts = {'hang': 0, 'reboot': 0, 'load_cycles': 0}
        self.stack_max = {}
        self.phase = 'start'
        self.con = None
        self.sink = vp.Sink()

    def _csv(self, name, header):
        f = open(os.path.join(self.dir, name), 'w', newline='', encoding='utf-8')
        w = csv.writer(f)
        w.writerow(header)
        f.flush()
        return (f, w)

    def row(self, which, values):
        with self.lock:
            f, w = which
            w.writerow(values)
            f.flush()

    def event(self, ev, detail=''):
        print('%s %s %s' % (now(), ev, detail), flush=True)
        self.row(self.events, [now(), int(time.time() - self.t0), ev, detail])

    def ping_row(self, path, t, sent, recv, p50, mx):
        self.row(self.pings, [path, t, sent, recv, p50, mx])

    # -- console -----------------------------------------------------------

    def open_console(self):
        if self.con:
            try:
                self.con.s.close()
            except Exception:
                pass
        for i in range(10):                 # Windows sometimes refuses at first
            try:
                self.con = vp.Console(self.a.port)
                break
            except Exception as e:
                if i == 9:
                    raise
                time.sleep(5)
        self.mark = 0

    def flush_log(self):
        c = self.con
        new = c.all[self.mark:]
        if new:
            self.clog.write(new)
            self.clog.flush()
        c.all, c.log, self.mark = '', [], 0     # keep memory flat over hours

    def cmd(self, line, wait=3):
        with self.lock:
            self.clog.write('\n[%s] >>> %s\n' % (now(), line))
        try:
            out = self.con.cmd(line, wait=wait)
        except Exception as e:
            out = ''
            with self.lock:
                self.clog.write('[%s] console error %r\n' % (now(), e))
        self.flush_log()
        return out

    def alive(self):
        for _ in range(3):
            out = self.cmd('free', wait=4)
            if 'Umem' in out or 'total' in out:
                return out
            time.sleep(10)
        return None

    # -- one sample -------------------------------------------------------

    def sample(self):
        free = self.alive()
        if free is None:
            return False
        v = {}
        m = re.search(r'(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+Umem', free)
        if m:
            tot, used, fr, mxu, mxf, nu, nf = map(int, m.groups())
            v.update(heap_used=used, heap_free=fr, heap_maxused=mxu, heap_nused=nu,
                     heap_maxfree=mxf)
        mp = self.cmd('echo info > /proc/mempool', wait=3)
        m = re.search(r'g_iob1:\s+\d+\s+\d+\s+(\d+)\s+(\d+)\s+(\d+)', mp)
        if m:
            v.update(iob_nused=int(m[1]), iob_nfree=int(m[2]), iob_nwaiter=int(m[3]))
        m = re.search(r'g_wrbuffer:\s+\d+\s+\d+\s+(\d+)', mp)
        if m:
            v['wrb_nused'] = int(m[1])
        ps = self.cmd('ps', wait=3)
        for st, used, cmdname in re.findall(
                r'(\d{7})\s+(\d{7})\s+[\d.]+%!?\s+[\d.]+%\s+(\S+)', ps):
            if cmdname in TASKS:
                v['stack_used_' + cmdname] = int(used)
                self.stack_max[cmdname] = max(self.stack_max.get(cmdname, 0), int(used))
        m = re.search(r'([\d.]+)%\s+Idle_Task', ps)
        if m:
            v['cpu_busy_pct'] = round(100 - float(m[1]), 1)
        wg = self.cmd('wg show', wait=3)
        m = re.search(r'latest handshake:\s*(.+?) ago', wg)
        if m:
            age = 0
            for n, u in re.findall(r'(\d+)\s+(hour|minute|second)', m[1]):
                age += int(n) * {'hour': 3600, 'minute': 60, 'second': 1}[u]
            if self.prev_age is not None and age + 5 < self.prev_age + self.a.interval:
                self.handshakes += 1
            self.prev_age = age
            v['handshake_age_s'] = age
        m = re.search(r'transfer:\s*(\d+) B received,\s*(\d+) B sent', wg)
        if m:
            v.update(wg_rx_bytes=int(m[1]), wg_tx_bytes=int(m[2]))
        v['handshakes'] = self.handshakes
        ic = self.cmd('ifconfig wg0', wait=3)
        m = re.search(r'IPv4\s+ARP\s+Dropped\s*\n\s*([0-9a-f]+)\s+([0-9a-f]+)\s+([0-9a-f]+)', ic)
        if m:
            v['wg0_rx_dropped'] = int(m[3], 16)
        m = re.search(r'Queued\s+Sent\s+Errors.*\n\s*([0-9a-f]+)\s+([0-9a-f]+)\s+([0-9a-f]+)', ic)
        if m:
            v['wg0_tx_errors'] = int(m[3], 16)
        m = re.search(r'Total Errors:\s*([0-9a-f]+)', ic)
        if m:
            v['wg0_total_errors'] = int(m[1], 16)
        up = self.cmd('cat /proc/uptime', wait=2)
        m = re.search(r'^\s*([\d.]+)\s*$', up, re.M)
        if m:
            u = float(m[1])
            if self.prev_uptime is not None and u + 5 < self.prev_uptime:
                self.counts['reboot'] += 1
                self.event('REBOOT', 'uptime %.0f -> %.0f s; see console.log' % (self.prev_uptime, u))
                self.prev_age = None
            self.prev_uptime = u
            v['uptime_s'] = u
        cols = ['time', 'elapsed_s', 'uptime_s', 'phase', 'heap_used', 'heap_free',
                'heap_maxused', 'heap_nused', 'heap_maxfree', 'iob_nused', 'iob_nfree',
                'iob_nwaiter', 'wrb_nused', 'handshake_age_s', 'handshakes',
                'wg_rx_bytes', 'wg_tx_bytes', 'wg0_rx_dropped', 'wg0_tx_errors',
                'wg0_total_errors', 'cpu_busy_pct'] + ['stack_used_' + t for t in TASKS]
        v.update(time=now(), elapsed_s=int(time.time() - self.t0), phase=self.phase)
        self.row(self.samples, [v.get(c, '') for c in cols])
        return True

    # -- recovery ---------------------------------------------------------

    def tunnel_up(self):
        out = self.cmd('ping -c 3 %s' % self.a.pc_wg, wait=8)
        return bool(re.search(r'[1-9] received', out))

    def ensure_tunnel(self):
        if self.tunnel_up():
            return True
        stamp = datetime.datetime.now(datetime.timezone.utc).strftime('%b %d %H:%M:%S %Y')
        self.cmd('date -s "%s"' % stamp, wait=2)
        for _ in range(5):
            time.sleep(6)
            if self.tunnel_up():
                self.event('TUNNEL', 'up after setting the board clock')
                return True
        self.event('TUNNEL', 'still down')
        return False

    def recover(self):
        self.counts['hang'] += 1
        pw, pl = self.ping_wg, self.ping_lan
        detail = ('console silent; last reply over wg0 %.0f s ago, over wlan0 %.0f s ago; '
                  'recent wg0 %s; wlan0 %s' % (time.time() - pw.last_ok, time.time() - pl.last_ok,
                                               pw.recent[-3:], pl.recent[-3:]))
        self.event('HANG', detail)
        try:
            self.con.drain(5)
            self.flush_log()
        except Exception:
            pass
        # Leave it alone for a while: does it come back by itself?
        time.sleep(120)
        if self.alive():
            self.event('HANG_END', 'console answered again without a reset')
            return
        try:
            self.con.s.close()
        except Exception:
            pass
        subprocess.run([sys.executable, '-m', 'esptool', '-c', 'esp32s3', '-p', self.a.port,
                        '--after', 'hard_reset', 'chip_id'], capture_output=True)
        self.event('RESET', 'esptool hard reset')
        time.sleep(45)
        self.open_console()
        self.prev_uptime = None
        self.prev_age = None
        self.ensure_tunnel()

    # -- load -------------------------------------------------------------

    def abort_iperf(self):
        ps = self.cmd('ps', wait=3)
        for pid in re.findall(r'^\s*\d+\s+(\d+)\s.*\biperf\b(?!_)', ps, re.M):
            self.cmd('iperf -a %s' % pid, wait=2)

    def run_phase(self, name, secs, start, stop=None):
        self.phase = name
        self.event('PHASE', name)
        res = start()
        end = time.time() + secs
        while time.time() < end:
            if not self.sample():
                return False
            time.sleep(max(0, min(self.a.interval - 15, end - time.time())))
        if stop:
            stop(res)
        return True

    def cycle(self):
        a, sink = self.a, self.sink
        bw = a.board_wg

        def tcp_tx():
            sink.reset(bw)
            self.cmd('iperf -c %s -B %s --time=170 &' % (a.pc_wg, bw), wait=1)
        def tcp_tx_end(_):
            time.sleep(12)
            self.event('LOAD', 'tcp board->pc %s Mbit/s' % sink.rate())
            self.abort_iperf()

        def tcp_rx():
            self.cmd('iperf -s -B %s &' % bw, wait=2)
            time.sleep(1)
            th = threading.Thread(target=self._safe, args=(vp.tcp_send, bw, 110), daemon=True)
            th.start()
            return th
        def tcp_rx_end(th):
            th.join(30)
            self.abort_iperf()

        def udp_rx():
            self.cmd('iperf -s -u -B %s &' % bw, wait=2)
            time.sleep(1)
            th = threading.Thread(target=self._safe, args=(vp.udp_send, bw, 55, a.udp_mbit),
                                  daemon=True)
            th.start()
            return th

        steps = [('tcp_tx', 180, tcp_tx, tcp_tx_end), ('tcp_rx', 120, tcp_rx, tcp_rx_end),
                 ('udp_rx', 60, udp_rx, tcp_rx_end),
                 ('idle', max(60, a.cycle - 360), lambda: None, None)]
        for name, secs, start, stop in steps:
            if not self.run_phase(name, secs, start, stop):
                return False
        self.counts['load_cycles'] += 1
        return True

    @staticmethod
    def _safe(fn, *args):
        try:
            fn(*args)
        except Exception:
            pass

    # -- main -------------------------------------------------------------

    def summary(self):
        s = dict(self.counts, handshakes=self.handshakes, stack_max=self.stack_max,
                 hours=round((time.time() - self.t0) / 3600, 2), dir=self.dir,
                 board=getattr(self, 'uname', '?'), args=vars(self.a))
        json.dump(s, open(os.path.join(self.dir, 'summary.json'), 'w'), indent=1)
        return s

    def main(self):
        if sys.platform == 'win32':         # keep the PC awake while this runs
            import ctypes
            ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001)
        self.open_console()
        self.uname = next((l.strip() for l in self.cmd('uname -a').splitlines()
                           if 'NuttX' in l), '?')
        lan = vp.board_addr(self.con, 'wlan0')
        self.flush_log()
        if not lan:
            sys.exit('wlan0 has no address')
        self.ping_wg = Pinger('wg0', self.a.board_wg, self.ping_row)
        self.ping_lan = Pinger('wlan0', lan, self.ping_row)
        self.ping_wg.start()
        self.ping_lan.start()
        self.event('START', '%s; wlan0 %s; %.1f h' % (self.uname, lan, self.a.hours))
        self.ensure_tunnel()
        self.abort_iperf()
        end = self.t0 + self.a.hours * 3600
        while time.time() < end:
            if not self.cycle():
                self.recover()
            self.summary()
        self.phase = 'end'
        self.sample()
        s = self.summary()
        self.event('END', json.dumps({k: s[k] for k in ('hang', 'reboot', 'load_cycles',
                                                         'handshakes', 'hours')}))


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('port')
    ap.add_argument('--hours', type=float, default=12)
    ap.add_argument('--cycle', type=int, default=900, help='seconds per load cycle')
    ap.add_argument('--interval', type=int, default=60, help='seconds between samples')
    ap.add_argument('--udp-mbit', type=float, default=10.0)
    ap.add_argument('--pc-wg', default='10.10.0.1')
    ap.add_argument('--board-wg', default='10.10.0.2')
    ap.add_argument('--out', default='output')
    Soak(ap.parse_args()).main()


if __name__ == '__main__':
    main()
