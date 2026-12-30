"""Measure throughput, latency and CPU load on an ESP32-S3, with and without
the WireGuard tunnel (Step 3 of issue #23).

    python scripts/kernel/verify-esp32s3-perf.py COM7 [--time 20] [--out DIR]

The board runs the image from build-esp32s3-kwg-perf.sh (in-kernel driver,
netutils/iperf, SCHED_CPULOAD_SYSCLK, console on USB-Serial/JTAG) and has
joined Wi-Fi.  The PC side is this script itself (no Docker, no iperf
install): a TCP/UDP sink on port 5001 counts what the board's iperf client
sends, and a TCP/UDP source feeds the board's iperf server, whose own report
gives the PC->board rate.  Both paths use the same code:

    wlan0: board 192.168.0.x  <->  PC LAN address
    wg0:   board 10.10.0.2    <->  PC tunnel address 10.10.0.1

so the only difference between the two columns is the tunnel.  Every run
uses the same image, the same AP and the same PC.  The board client is
bound (-B) to the path's address; without it the board sends from wlan0's
address and the PC's WireGuard drops the packets.

The Windows firewall must let TCP/UDP 5001 in from the board on both
interfaces (output/allow-wg-tunnel-inbound.ps1 does it, as Administrator).

Nothing secret is printed: wg show output is not captured, and the console
lines that could carry a key are filtered.
"""
import argparse
import datetime
import json
import os
import re
import socket
import statistics
import subprocess
import sys
import threading
import time

try:
    import serial
except ImportError:
    sys.exit('pyserial is required: pip install pyserial')

PROMPT = b'nsh> '
SECRET = re.compile(r'(?i)(private[ _-]?key|preshared[ _-]?key)\s*[:=]?\s*\S+')
PORT = 5001


class Console:
    def __init__(self, port):
        self.s = serial.Serial()
        self.s.port = port
        self.s.baudrate = 115200
        self.s.timeout = 0.2
        self.s.write_timeout = 5
        self.s.dtr = False      # on USB-Serial/JTAG these drive reset/strap
        self.s.rts = False
        self.s.open()
        self.log = []
        self.all = ''

    def cmd(self, line, wait=3.0, until_prompt=True):
        self.s.reset_input_buffer()
        self.s.write(line.encode() + b'\r\n')
        buf = b''
        t0 = time.time()
        while time.time() - t0 < wait:
            buf += self.s.read(4096)
            if until_prompt and buf.rstrip().endswith(PROMPT.rstrip()) \
               and buf.count(PROMPT) >= 1 and time.time() - t0 > 0.3:
                break
        out = SECRET.sub(r'\1: ***', buf.decode('utf-8', 'replace'))
        self.log.append('>>> %s\n%s' % (line, out))
        self.all += out
        return out

    def mark(self):
        return len(self.all)

    def since(self, mark):
        return self.all[mark:]

    def drain(self, secs):
        buf = b''
        t0 = time.time()
        while time.time() - t0 < secs:
            buf += self.s.read(4096)
        out = SECRET.sub(r'\1: ***', buf.decode('utf-8', 'replace'))
        self.log.append('... %s' % out)
        self.all += out
        return out


def sh(args, timeout=None, check=False):
    r = subprocess.run(args, capture_output=True, text=True, timeout=timeout,
                       encoding='utf-8', errors='replace')
    if check and r.returncode != 0:
        raise RuntimeError('%s failed: %s' % (args, r.stderr.strip()))
    return r


class Sink:
    """Counts bytes arriving on TCP and UDP port 5001 from one peer address.
    rate() is bytes over first-to-last arrival, in Mbit/s."""

    def __init__(self, port=PORT):
        self.lock = threading.Lock()
        self.reset(None)
        self.tcp = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.tcp.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.tcp.bind(('0.0.0.0', port)); self.tcp.listen(4)
        self.udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.udp.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 4 << 20)
        self.udp.bind(('0.0.0.0', port))
        threading.Thread(target=self._accept, daemon=True).start()
        threading.Thread(target=self._udp, daemon=True).start()

    def reset(self, peer):
        with getattr(self, 'lock', threading.Lock()):
            self.peer, self.n, self.pkts, self.t0, self.t1 = peer, 0, 0, None, None

    def _count(self, addr, n):
        if self.peer and addr != self.peer:
            return
        now = time.perf_counter()
        with self.lock:
            if self.t0 is None:
                self.t0 = now
            self.t1 = now; self.n += n; self.pkts += 1

    def _accept(self):
        while True:
            c, (addr, _) = self.tcp.accept()
            threading.Thread(target=self._drain, args=(c, addr), daemon=True).start()

    def _drain(self, c, addr):
        with c:
            while True:
                d = c.recv(65536)
                if not d:
                    return
                self._count(addr, len(d))

    def _udp(self):
        while True:
            d, (addr, _) = self.udp.recvfrom(65536)
            self._count(addr, len(d))

    def rate(self):
        with self.lock:
            if not self.t0 or self.t1 - self.t0 < 0.5:
                return None
            return round(self.n * 8 / (self.t1 - self.t0) / 1e6, 2)


def tcp_send(host, secs, port=PORT):
    s = socket.create_connection((host, port), timeout=10)
    buf = b'\0' * 8192
    end = time.perf_counter() + secs
    try:
        while time.perf_counter() < end:
            s.sendall(buf)
    finally:
        s.close()


def udp_send(host, secs, mbit, size=1372, port=PORT):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    gap = size * 8 / (mbit * 1e6)
    t = time.perf_counter(); end = t + secs; seq = 0
    while t < end:
        s.sendto(seq.to_bytes(4, 'big') + b'\0' * (size - 4), (host, port))
        seq += 1; t += gap
        while time.perf_counter() < t:
            pass
    s.close()
    return seq


def mbps(text):
    """Last iperf rate in Mbit/s from NuttX or iperf 2 output."""
    vals = []
    for num, unit in re.findall(r'([\d.]+)\s*([KMG])bits/sec', text):
        vals.append(float(num) * {'K': 1e-3, 'M': 1.0, 'G': 1e3}[unit])
    return vals[-1] if vals else None


def nuttx_rate(text, secs=None):
    """NuttX iperf prints '  0.00-  20.00 sec   1234567 Bytes   0.49 Mbits/sec'.
    A server (secs given) reports every secs and keeps going after the sender
    stops: take its first 0-to-secs line.  A client prints a 0-to-end total
    last: take the last 0.00- line."""
    lines = re.findall(r'0\.00-\s*([\d.]+) sec\s+\d+ Bytes\s+([\d.]+) Mbits/sec', text)
    if secs is not None:
        lines = [l for l in lines if abs(float(l[0]) - secs) < 0.5]
        return float(lines[0][1]) if lines else None
    return float(lines[-1][1]) if lines else None


def ping_stats(host, count, interval_ms=200):
    # Windows ping has no interval flag; -n count, 1 s apart.  Good enough
    # for p50/p99 over 50-100 samples.
    r = subprocess.run(['ping', '-n', str(count), '-w', '1000', host], capture_output=True,
                       timeout=count * 2 + 30)
    r.stdout = r.stdout.decode('ascii', 'replace')
    times = [float(t) for t in re.findall(r'[=<]\s*(\d+)\s*ms\s+TTL', r.stdout)]
    lost = count - len(times)
    if not times:
        return {'sent': count, 'recv': 0}
    samples = list(times)
    times.sort()
    p = lambda q: times[min(len(times) - 1, int(round(q * (len(times) - 1))))]
    return {'sent': count, 'recv': len(times), 'loss_pct': 100.0 * lost / count,
            'p50_ms': p(0.50), 'p99_ms': p(0.99), 'max_ms': times[-1],
            'mean_ms': round(statistics.mean(times), 1), 'samples_ms': samples}


def cpuload(con):
    """CPU busy % = 100 - the Idle_Task CPU column of ps (SCHED_CPULOAD_SYSCLK,
    time constant 2 s, so sample at least a few seconds into a run)."""
    out = con.cmd('ps', wait=3)
    m = re.search(r'([\d.]+)%\s+Idle_Task', out)
    return round(100.0 - float(m.group(1)), 1) if m else None


def bg_pid(out):
    m = re.search(r'iperf \[(\d+):\d+\]', out)
    return m.group(1) if m else None


def abort_all(con):
    for pid in re.findall(r'^\s*\d+\s+(\d+)\s.*\biperf\b(?!_)', con.cmd('ps', wait=3), re.M):
        con.cmd('iperf -a %s' % pid, wait=2)


def board_addr(con, ifname):
    out = con.cmd('ifconfig %s' % ifname, wait=2)
    m = re.search(r'inet addr:([\d.]+)', out)
    return m.group(1) if m else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('port')
    ap.add_argument('--time', type=int, default=20)
    ap.add_argument('--pings', type=int, default=50)
    ap.add_argument('--pc-wg', default='10.10.0.1')
    ap.add_argument('--board-wg', default='10.10.0.2')
    ap.add_argument('--pc-lan', default=None,
                    help='PC address on the board\'s LAN (default: guessed)')
    ap.add_argument('--udp-mbit', type=float, default=20.0)
    ap.add_argument('--label', default='baseline',
                    help='what this run is (image/config), kept in the JSON and CSV')
    ap.add_argument('--out', default='output/perf')
    a = ap.parse_args()

    try:
        con = Console(a.port)
    except serial.SerialException as e:
        sys.exit('No board on %s (%s). Connect the ESP32-S3 USB port and retry.'
                 % (a.port, e))
    if PROMPT.strip() not in con.cmd('', wait=2).encode():
        sys.exit('No NSH prompt on %s.' % a.port)
    uname = con.cmd('uname -a', wait=2).splitlines()
    uname = next((l for l in uname if 'NuttX' in l), '?').strip()
    board_lan = board_addr(con, 'wlan0')
    if not board_lan or board_lan == '0.0.0.0':
        sys.exit('wlan0 has no address: join Wi-Fi first (nsh_wifi.py --save).')
    if a.pc_lan is None:
        prefix = board_lan.rsplit('.', 1)[0] + '.'
        r = sh(['ipconfig'])
        cands = [x for x in re.findall(r'IPv4[^:]*:\s*([\d.]+)', r.stdout)
                 if x.startswith(prefix)]
        if not cands:
            sys.exit('Cannot find the PC address on %s0/24; pass --pc-lan.' % prefix)
        a.pc_lan = cands[0]
    if board_addr(con, 'wg0') != a.board_wg:
        con.cmd('wg set address %s/24' % a.board_wg, wait=2)

    # The tunnel must be up before anything is measured, or the wg0 column
    # silently comes back empty. The usual reason it is not: NTP failed at
    # boot, the board's clock is back at 1970, and the PC's WireGuard drops
    # the handshake because its TAI64N timestamp is older than the last one
    # it accepted from this key (replay protection). Set the clock from the
    # PC and give the driver a REKEY_TIMEOUT (5 s) or two to retry.
    def tunnel_up():
        out = con.cmd('ping -c 3 %s' % a.pc_wg, wait=8)
        return bool(re.search(r'[1-9] received', out))

    if not tunnel_up():
        year = re.search(r'(19|20)\d\d', con.cmd('date', wait=2))
        res_clock = 'board clock %s; set from PC' % (year.group(0) if year else '?')
        print('tunnel down before the run (%s)' % res_clock)
        now = datetime.datetime.now(datetime.timezone.utc).strftime('%b %d %H:%M:%S %Y')
        con.cmd('date -s "%s"' % now, wait=2)
        for _ in range(3):
            time.sleep(6)
            if tunnel_up():
                break
        else:
            sys.exit('wg0 tunnel is down (no handshake): not measuring. '
                     'Check the PC tunnel is active and "wg show" on the board.')

    sink = Sink()
    T = a.time
    res = {'when': datetime.datetime.now().isoformat(timespec='seconds'),
           'board': uname, 'time_s': T, 'label': a.label,
           'udp_offered_mbit': a.udp_mbit, 'pings': a.pings, 'paths': {}}
    paths = [('wlan0', a.pc_lan, board_lan), ('wg0', a.pc_wg, a.board_wg)]
    abort_all(con)
    res['ifconfig_start'] = con.cmd('ifconfig', wait=3)

    for name, pc, board in paths:
        r = {}
        print('== %s: PC %s, board %s' % (name, pc, board))
        r['cpu_idle_pct'] = cpuload(con)

        # TCP board -> PC, with CPU load sampled mid-run
        sink.reset(board)
        m0 = con.mark()
        con.cmd('iperf -c %s -B %s --time=%d &' % (pc, board, T), wait=1, until_prompt=False)
        time.sleep(T / 2)
        r['cpu_tcp_tx_pct'] = cpuload(con)
        con.drain(T / 2 + 4)
        r['tcp_tx_mbps'] = sink.rate()
        r['tcp_tx_board_mbps'] = nuttx_rate(con.since(m0))
        abort_all(con)

        # UDP board -> PC (1372 B fits the 1420 tunnel MTU; same size on wlan0)
        sink.reset(board)
        out = con.cmd('iperf -c %s -B %s -u --len=1372 --time=%d' % (pc, board, T), wait=T + 6)
        r['udp_tx_mbps'] = sink.rate()              # what reached the PC
        r['udp_tx_board_mbps'] = nuttx_rate(out)    # what the board's sendto() accepted
        r['udp_tx_pkts'] = sink.pkts
        if r['udp_tx_mbps'] and r['udp_tx_board_mbps']:
            r['udp_tx_loss_pct'] = round(100 * (1 - r['udp_tx_mbps'] / r['udp_tx_board_mbps']), 1)
        abort_all(con)

        # TCP PC -> board: the board's server reports the rate
        m = con.mark()
        con.cmd('iperf -s -B %s --interval=%d &' % (board, T), wait=2)
        time.sleep(1)
        th = threading.Thread(target=tcp_send, args=(board, T)); th.start()
        time.sleep(T / 2)
        r['cpu_tcp_rx_pct'] = cpuload(con)
        th.join()
        con.drain(4)
        r['tcp_rx_mbps'] = nuttx_rate(con.since(m), T)
        abort_all(con)

        # UDP PC -> board at a fixed offered load
        m = con.mark()
        con.cmd('iperf -s -u -B %s --interval=%d &' % (board, T), wait=2)
        time.sleep(1)
        r['udp_rx_offered_pkts'] = udp_send(board, T, a.udp_mbit)
        r['udp_rx_offered_mbps'] = a.udp_mbit
        con.drain(4)
        r['udp_rx_mbps'] = nuttx_rate(con.since(m), T)
        if r['udp_rx_mbps']:
            r['udp_rx_loss_pct'] = round(100 * (1 - r['udp_rx_mbps'] / a.udp_mbit), 1)
        abort_all(con)

        # ping from the PC, idle and while the board sends TCP
        r['ping_idle'] = ping_stats(board, a.pings)
        sink.reset(board)
        con.cmd('iperf -c %s -B %s --time=%d &' % (pc, board, a.pings + 10), wait=1, until_prompt=False)
        time.sleep(2)
        r['ping_load'] = ping_stats(board, a.pings)
        con.drain(2)
        abort_all(con)

        res['paths'][name] = r
        print(json.dumps(r, indent=1))

    res['ifconfig_end'] = con.cmd('ifconfig', wait=3)
    res['free'] = con.cmd('free', wait=2)
    res['ps'] = con.cmd('ps', wait=3)

    os.makedirs(a.out, exist_ok=True)
    stamp = datetime.datetime.now().strftime('%Y%m%d-%H%M%S')
    with open(os.path.join(a.out, 'perf-%s.json' % stamp), 'w', encoding='utf-8') as f:
        json.dump(res, f, indent=1, ensure_ascii=False)
    with open(os.path.join(a.out, 'perf-%s.log' % stamp), 'w', encoding='utf-8') as f:
        f.write('\n'.join(con.log))

    rows = [('TCP board->PC (Mbit/s)', 'tcp_tx_mbps'), ('TCP PC->board (Mbit/s)', 'tcp_rx_mbps'),
            ('UDP board->PC: board sent (Mbit/s)', 'udp_tx_board_mbps'),
            ('UDP board->PC: PC received (Mbit/s)', 'udp_tx_mbps'), ('  loss (%)', 'udp_tx_loss_pct'),
            ('UDP PC->board, %g offered (Mbit/s)' % a.udp_mbit, 'udp_rx_mbps'),
            ('  not received (%)', 'udp_rx_loss_pct'),
            ('CPU busy at idle (%)', 'cpu_idle_pct'), ('CPU busy, TCP TX (%)', 'cpu_tcp_tx_pct'),
            ('CPU busy, TCP RX (%)', 'cpu_tcp_rx_pct')]
    print('\n| | wlan0 | wg0 |\n|---|---|---|')
    w, g = res['paths']['wlan0'], res['paths']['wg0']
    for label, k in rows:
        print('| %s | %s | %s |' % (label, w.get(k, '-'), g.get(k, '-')))
    for k in ('ping_idle', 'ping_load'):
        f = lambda d: '%s / %s ms (%d/%d)' % (d.get('p50_ms'), d.get('p99_ms'), d['recv'], d['sent'])
        print('| ping %s p50/p99 | %s | %s |' % (k[5:], f(w[k]), f(g[k])))
    print('\nsaved under %s' % a.out)


if __name__ == '__main__':
    main()
