#!/usr/bin/env python3
"""Where the CPU goes when TCP runs through wg0 on the ESP32-S3.

Needs an image built from the local perf/wg-prof branch: the driver prints
"wgprof <stage> n=<calls> cyc=<cycles> pct=<% of the 3 s span>" lines every
3 s while traffic flows. This script runs TCP board -> PC and PC -> board on
wlan0 and on wg0, saves `ps` in the middle of each run (per-thread CPU,
SCHED_CPULOAD_SYSCLK) and the wgprof lines, and writes CSV summaries.

  python scripts/kernel/prof-esp32s3-wg.py COM7 [--time 20] [--out DIR]
"""
import argparse
import csv
import datetime
import importlib.util
import os
import re
import sys
import threading
import time

here = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location(
    'vp', os.path.join(here, 'verify-esp32s3-perf.py'))
vp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(vp)

PROF = re.compile(r'wgprof (\w+) n=(\d+) cyc=(\d+) pct=([\d.]+)')
SPAN = re.compile(r'wgprof span=(\d+)')
PS = re.compile(r'^\s*(\d+)\s+\d+\s+.*\s([\d.]+)%\s+(\S.*?)\s*$', re.M)  # last % = CPU column


def parse_prof(text):
    """Sum the wgprof blocks of one run: stage -> [calls, cycles]; span."""
    tot, span = {}, 0
    for st, n, cyc, _ in PROF.findall(text):
        t = tot.setdefault(st, [0, 0])
        t[0] += int(n)
        t[1] += int(cyc)
    for s in SPAN.findall(text):
        span += int(s)
    return tot, span


def parse_ps(text):
    """name -> CPU % from the ps CPU column."""
    rows = {}
    for _, cpu, name in PS.findall(text):
        rows[name.split()[0]] = float(cpu)
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('port')
    ap.add_argument('--time', type=int, default=20)
    ap.add_argument('--pc-wg', default='10.10.0.1')
    ap.add_argument('--board-wg', default='10.10.0.2')
    ap.add_argument('--out', default='output/prof')
    a = ap.parse_args()

    con = vp.Console(a.port)
    con.cmd('', wait=2)
    uname = next((l.strip() for l in con.cmd('uname -a', wait=2).splitlines()
                  if 'NuttX' in l), '?')
    lan = vp.board_addr(con, 'wlan0')
    if not lan:
        sys.exit('wlan0 has no address')
    prefix = lan.rsplit('.', 1)[0] + '.'
    pc_lan = [x for x in re.findall(r'IPv4[^:]*:\s*([\d.]+)',
                                    vp.sh(['ipconfig']).stdout)
              if x.startswith(prefix)][0]
    if not re.search(r'[1-9] received',
                     con.cmd('ping -c 3 %s' % a.pc_wg, wait=8)):
        now = datetime.datetime.now(datetime.timezone.utc)
        con.cmd('date -s "%s"' % now.strftime('%b %d %H:%M:%S %Y'), wait=2)
        time.sleep(12)
        # The PC may hold a later timestamp for this key (a boot with a bad
        # clock): a handshake the PC starts does not depend on it.
        vp.sh(['ping', '-n', '3', a.pc_wg.rsplit('.', 1)[0] + '.2'])
        if not re.search(r'[1-9] received',
                         con.cmd('ping -c 3 %s' % a.pc_wg, wait=8)):
            sys.exit('wg0 tunnel is down')

    sink = vp.Sink()
    T = a.time
    stamp = datetime.datetime.now().strftime('%Y%m%d-%H%M%S')
    out = os.path.join(a.out, stamp)
    os.makedirs(out, exist_ok=True)
    stages, threads, rates = [], [], []
    vp.abort_all(con)
    con.drain(4)                               # let a pending dump pass

    for name, pc, board in (('wlan0', pc_lan, lan),
                            ('wg0', a.pc_wg, a.board_wg)):
        for direction in ('tx', 'rx'):
            run = '%s-%s' % (name, direction)
            print('==', run)
            m = con.mark()
            if direction == 'tx':
                sink.reset(board)
                con.cmd('iperf -c %s -B %s --time=%d &' % (pc, board, T),
                        wait=1, until_prompt=False)
                time.sleep(T / 2)
                ps = con.cmd('ps', wait=3)
                con.drain(T / 2 + 4)
                rate = sink.rate()
            else:
                con.cmd('iperf -s -B %s --interval=%d &' % (board, T), wait=2)
                time.sleep(1)
                th = threading.Thread(target=vp.tcp_send, args=(board, T))
                th.start()
                time.sleep(T / 2)
                ps = con.cmd('ps', wait=3)
                th.join()
                con.drain(5)
                rate = vp.nuttx_rate(con.since(m), T)
            vp.abort_all(con)
            text = con.since(m)
            open(os.path.join(out, run + '.log'), 'w', encoding='utf-8').write(text)
            tot, span = parse_prof(text)
            rates.append({'run': run, 'tcp_mbps': rate, 'prof_span_cycles': span})
            for st, (n, cyc) in tot.items():
                stages.append({'run': run, 'stage': st, 'calls': n, 'cycles': cyc,
                               'cycles_per_call': round(cyc / n) if n else '',
                               'pct_of_span': round(100.0 * cyc / span, 2) if span else ''})
            for th_name, cpu in sorted(parse_ps(ps).items(), key=lambda x: -x[1]):
                threads.append({'run': run, 'thread': th_name, 'cpu_pct': cpu})
            print(rate, 'Mbit/s;', {k: v[1] for k, v in tot.items()})
            con.drain(4)

    for fn, rows in (('stages.csv', stages), ('threads.csv', threads),
                     ('rates.csv', rates)):
        with open(os.path.join(out, fn), 'w', newline='') as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)
    open(os.path.join(out, 'board.txt'), 'w').write(uname + '\n')
    print('written', out)


if __name__ == '__main__':
    main()
