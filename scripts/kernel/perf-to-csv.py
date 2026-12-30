"""Collect the JSON files written by verify-esp32s3-perf.py into CSV.

    python scripts/kernel/perf-to-csv.py output/perf [--out DIR]

Writes, in DIR (default: the input directory):

  results.csv       one row per run, path and metric (long format):
                    run,label,when,board,duration_s,path,metric,value,unit
  ping-samples.csv  every Windows ping RTT: run,label,path,phase,seq,rtt_ms
  summary.csv       per label, path and metric: runs, mean, min, max
  netdev-counters.csv  NuttX ifconfig counters (CONFIG_NETDEV_STATISTICS) at
                    the start and end of each run, and the difference

Long format so that runs with different metric sets still line up, and so a
spreadsheet pivot (metric x path) gives the summary table directly.
"""
import argparse
import csv
import glob
import json
import os
import re

UNITS = {'mbps': 'Mbit/s', 'pct': '%', 'pkts': 'packets', 'ms': 'ms'}
DESC = {
    'tcp_tx_mbps': 'TCP board->PC, received by PC',
    'tcp_tx_board_mbps': 'TCP board->PC, reported by board',
    'tcp_rx_mbps': 'TCP PC->board, reported by board',
    'udp_tx_board_mbps': 'UDP board->PC, accepted by board sendto()',
    'udp_tx_mbps': 'UDP board->PC, received by PC',
    'udp_tx_loss_pct': 'UDP board->PC, lost between board and PC',
    'udp_tx_pkts': 'UDP board->PC, datagrams received by PC',
    'udp_rx_offered_mbps': 'UDP PC->board, offered by PC',
    'udp_rx_offered_pkts': 'UDP PC->board, datagrams sent by PC',
    'udp_rx_mbps': 'UDP PC->board, reported by board',
    'udp_rx_loss_pct': 'UDP PC->board, offered but not received',
    'cpu_idle_pct': 'CPU busy, no traffic',
    'cpu_tcp_tx_pct': 'CPU busy, during TCP board->PC',
    'cpu_tcp_rx_pct': 'CPU busy, during TCP PC->board',
}


def ifstats(text):
    """Parse NuttX ifconfig (CONFIG_NETDEV_STATISTICS) into
    {ifname: {counter: int}}.  Counters are printed in hex."""
    out = {}
    blocks = re.split(r'\n(?=\w+\tLink encap)', text)
    for b in blocks:
        m = re.match(r'\s*(?:ifconfig\s*)?(\w+)\tLink encap', b)
        if not m:
            continue
        name, d = m.group(1), {}
        rx = re.search(r'RX: Received Fragment Errors\s+Bytes\s+(\w+) (\w+) (\w+) (\w+)'
                       r'\s+IPv4\s+ARP\s+Dropped\s+(\w+) (\w+) (\w+)', b)
        tx = re.search(r'TX: Queued\s+Sent\s+Errors\s+Timeouts\s+Bytes\s+'
                       r'(\w+) (\w+) (\w+) (\w+) (\w+)', b)
        te = re.search(r'Total Errors: (\w+)', b)
        if rx:
            for k, v in zip(('rx_packets', 'rx_fragments', 'rx_errors', 'rx_bytes',
                             'rx_ipv4', 'rx_arp', 'rx_dropped'), rx.groups()):
                d[k] = int(v, 16)
        if tx:
            for k, v in zip(('tx_queued', 'tx_sent', 'tx_errors', 'tx_timeouts',
                             'tx_bytes'), tx.groups()):
                d[k] = int(v, 16)
        if te:
            d['total_errors'] = int(te.group(1), 16)
        if d:
            out[name] = d
    return out


IFDESC = {
    'tx_queued': 'packets the stack handed to the driver',
    'tx_sent': 'packets the driver reported done (netdev_lower_txdone)',
    'tx_errors': 'wg0: outer UDP sendto() failures; wlan0: driver TX errors',
    'total_errors': 'wg0: packets wg_transmit() dropped (queue full, no peer, ...)',
    'rx_dropped': 'received packets the stack dropped',
    'rx_packets': 'packets received',
}


def unit(key):
    return UNITS.get(key.rsplit('_', 1)[-1], '')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('indir')
    ap.add_argument('--out')
    a = ap.parse_args()
    out = a.out or a.indir
    os.makedirs(out, exist_ok=True)
    files = sorted(glob.glob(os.path.join(a.indir, 'perf-*.json')))
    with open(os.path.join(out, 'results.csv'), 'w', newline='', encoding='utf-8') as fr, \
         open(os.path.join(out, 'ping-samples.csv'), 'w', newline='', encoding='utf-8') as fp:
        wr, wp = csv.writer(fr), csv.writer(fp)
        wr.writerow(['run', 'label', 'when', 'board', 'duration_s', 'path',
                     'metric', 'description', 'value', 'unit'])
        wp.writerow(['run', 'label', 'path', 'phase', 'seq', 'rtt_ms'])
        for f in files:
            d = json.load(open(f, encoding='utf-8'))
            run = os.path.basename(f)[5:-5]
            label = d.get('label', 'baseline')
            for path, r in d['paths'].items():
                for k, v in r.items():
                    if isinstance(v, dict):         # ping_idle / ping_load
                        phase = k[5:]
                        for sk in ('sent', 'recv', 'loss_pct', 'p50_ms', 'p99_ms',
                                   'max_ms', 'mean_ms'):
                            if sk in v:
                                wr.writerow([run, label, d['when'], d['board'], d['time_s'],
                                             path, '%s_%s' % (k, sk),
                                             'Windows ping to board, %s' % (
                                                 'no traffic' if phase == 'idle'
                                                 else 'while board sends TCP'),
                                             v[sk], unit(sk) if sk not in ('sent', 'recv')
                                             else 'packets'])
                        for i, t in enumerate(v.get('samples_ms', [])):
                            wp.writerow([run, label, path, phase, i, t])
                    else:
                        wr.writerow([run, label, d['when'], d['board'], d['time_s'], path,
                                     k, DESC.get(k, ''), '' if v is None else v, unit(k)])
    # interface counters over each whole run (end minus start)
    with open(os.path.join(out, 'netdev-counters.csv'), 'w', newline='', encoding='utf-8') as fc:
        wc = csv.writer(fc)
        wc.writerow(['run', 'label', 'interface', 'counter', 'description',
                     'start', 'end', 'delta'])
        for f in files:
            d = json.load(open(f, encoding='utf-8'))
            if 'ifconfig_start' not in d:
                continue
            run = os.path.basename(f)[5:-5]
            s0, s1 = ifstats(d['ifconfig_start']), ifstats(d['ifconfig_end'])
            for ifn in sorted(s1):
                for k, v in s1[ifn].items():
                    v0 = s0.get(ifn, {}).get(k)
                    wc.writerow([run, d.get('label', ''), ifn, k, IFDESC.get(k, ''),
                                 v0, v, '' if v0 is None else v - v0])
    # summary over the runs that share a label
    acc = {}
    with open(os.path.join(out, 'results.csv'), newline='', encoding='utf-8') as fr:
        for row in csv.DictReader(fr):
            try:
                v = float(row['value'])
            except ValueError:
                continue
            key = (row['label'], row['path'], row['metric'])
            acc.setdefault(key, {'desc': row['description'], 'unit': row['unit'],
                                 'vals': []})['vals'].append(v)
    with open(os.path.join(out, 'summary.csv'), 'w', newline='', encoding='utf-8') as fs:
        ws = csv.writer(fs)
        ws.writerow(['label', 'path', 'metric', 'description', 'unit',
                     'runs', 'mean', 'min', 'max'])
        for (label, path, metric), e in sorted(acc.items()):
            v = e['vals']
            ws.writerow([label, path, metric, e['desc'], e['unit'], len(v),
                         round(sum(v) / len(v), 2), min(v), max(v)])
    print('%d runs -> %s' % (len(files), out))


if __name__ == '__main__':
    main()
