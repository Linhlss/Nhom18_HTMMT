"""Collect scoped kernel counters while the Mininet runner owns the workload."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import subprocess
import threading
import time

from backend.web.common import atomic_json
from control import networkctl
from topology.model import HOSTS, LINKS, SWITCHES, SUBNETS, flow_rules, flow_signature

ROOT_NS = 'root'
INTERFACES = {
    f'{node}-eth{port}': node if node in HOSTS else ROOT_NS
    for left, right, left_port, right_port, *_ in LINKS
    for node, port in ((left, left_port), (right, right_port))
}
NAMESPACES = (ROOT_NS, *HOSTS)
FIELDS = ('bytes', 'packets', 'dropped')
INTERVAL_NS = 10**9
MAX_WINDOW_NS = 1_600_000_000
MAX_READ_NS = 300_000_000
MAX_PEER_SKEW_NS = 100_000_000  # both ends of a link are read at most this far apart


def read_command(namespace, *command):
    if namespace == ROOT_NS:
        return subprocess.run(command, text=True, capture_output=True, check=True, timeout=4).stdout
    result = networkctl.request({'action': 'exec', 'host': namespace, 'argv': list(command), 'timeout': 4}, timeout=6)
    if result.get('success') is not True or result.get('returncode') != 0:
        raise RuntimeError(f'Cannot read {namespace}: {command[0]} (rc={result.get("returncode")})')
    return result['stdout']


def counter_snapshot(namespace):
    started = time.monotonic_ns()
    output = read_command(namespace, 'sh', '-c', 'ip -s -j link show && tc -s -j qdisc show')
    finished = time.monotonic_ns()
    decoder = json.JSONDecoder()
    links, end = decoder.raw_decode(output)
    qdiscs, _ = decoder.raw_decode(output[end:].lstrip())
    ports = {item['ifname']: item for item in links if INTERFACES.get(item['ifname']) == namespace}
    for qdisc in qdiscs:
        # Congestion drops packets in the HTB/netem queue. Interface counters do not include them.
        if qdisc.get('root') and qdisc.get('dev') in ports:
            ports[qdisc['dev']]['qdisc_drops'] = qdisc['drops']
    return {'monotonic_ns': (started + finished) // 2, 'read_ns': finished - started,
            'utc': datetime.now(timezone.utc).isoformat(), 'ports': ports}


def interface_shaping(item):
    interface, namespace = item
    return interface, {
        'class': read_command(namespace, 'tc', 'class', 'show', 'dev', interface).strip(),
        'qdisc': read_command(namespace, 'tc', 'qdisc', 'show', 'dev', interface).strip(),
    }


def conditions():
    with ThreadPoolExecutor(max_workers=8) as pool:
        shaping = dict(pool.map(interface_shaping, INTERFACES.items()))
        dumps = pool.map(lambda switch: read_command(ROOT_NS, 'ovs-ofctl', '-O', 'OpenFlow13', 'dump-flows', switch), SWITCHES)
        flows = dict(zip(SWITCHES, dumps))
    audit = networkctl.RUNTIME / 'apply.jsonl'
    return {'shaping': shaping, 'flows': flows, 'apply_size': audit.stat().st_size if audit.exists() else 0,
            'boot_id': Path('/proc/sys/kernel/random/boot_id').read_text().strip()}


class Collector:
    """Keep raw counters and condition snapshots even if a run is interrupted."""
    def __init__(self, output):
        self.output = output
        self.stop = threading.Event()
        self.samples = []
        self.before = None
        self.thread = None
        self.error = None

    def prepare(self):
        try:
            self.before = conditions()
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
            self.error = str(error)

    def start(self, start_ns, end_ns):
        if self.error:
            return
        self.thread = threading.Thread(target=self.collect, args=(start_ns, end_ns), daemon=True)
        self.thread.start()

    def collect(self, start_ns, end_ns):
        with ThreadPoolExecutor(max_workers=len(NAMESPACES)) as pool:
            for target_ns in range(start_ns, end_ns, INTERVAL_NS):
                if self.stop.wait(max(0, (target_ns - time.monotonic_ns()) / INTERVAL_NS)):
                    return
                futures = {name: pool.submit(counter_snapshot, name) for name in NAMESPACES}
                sample = {}
                for name, future in futures.items():
                    try:
                        sample[name] = future.result()
                    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
                        sample[name] = {'error': str(error)}
                self.samples.append(sample)

    def finish(self):
        self.stop.set()
        if self.thread:
            self.thread.join()
        after = None
        if self.before:
            try:
                after = conditions()
            except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
                self.error = str(error)
        atomic_json(self.output, {'schema_version': 1, 'before': self.before, 'after': after,
                                  'samples': self.samples, 'error': self.error})


def verified_shaping(shaping):
    rates = {}
    for left, right, lp, rp, rate, delay, queue in LINKS:
        for interface in (f'{left}-eth{lp}', f'{right}-eth{rp}'):
            item = shaping[interface]
            match = re.search(r'(?m)^class htb .*?\brate (\d+(?:\.\d+)?)Mbit\b.*?\bceil (\d+(?:\.\d+)?)Mbit\b', item['class'])
            if (not match or any(float(v) != rate for v in match.groups())
                    or 'qdisc htb ' not in item['qdisc']
                    or not re.search(rf'qdisc netem .*?\blimit {queue}\b', item['qdisc'])
                    or (delay != '0ms' and not re.search(rf'\bdelay {re.escape(delay)}\b', item['qdisc']))):
                raise ValueError(f'HTB/netem at {interface} does not match the testbed configuration')
            rates[interface] = float(match[1])
    return rates


def observed_paths(conditions_before, conditions_after, profile, clients):
    rules = flow_rules(profile)
    for snapshot in (conditions_before, conditions_after):
        for switch in SWITCHES:
            if flow_signature(snapshot[switch]) != flow_signature('\n'.join(rules[switch])):
                raise ValueError(f'OpenFlow rules differ on {switch}')
    paths = {}
    for client in sorted(set(clients)):
        pattern = re.compile(rf'nw_src={re.escape(SUBNETS[client])},.*?actions=output:([23])\b')
        counts = []
        for snapshot in (conditions_before, conditions_after):
            matches = [line for line in snapshot['leaf1'].splitlines() if pattern.search(line) and 'in_port=1,' in line]
            if len(matches) != 1:
                raise ValueError(f'Expected one forward rule for {client}')
            counts.append((pattern.search(matches[0])[1], int(re.search(r'\bn_packets=(\d+)', matches[0])[1])))
        if counts[0][0] != counts[1][0] or counts[1][1] <= counts[0][1]:
            raise ValueError(f'No positive matching OpenFlow counter delta for {client}')
        paths[client] = {'spine': 'spine1' if counts[1][0] == '2' else 'spine2',
                         'packets_delta': counts[1][1] - counts[0][1]}
    return paths


def link_windows(samples, measured, rates):
    start_ns = measured['measurement_start_mono_ns']
    end_ns = measured['measurement_end_mono_ns']
    rows = []
    for index, (previous, current) in enumerate(zip(samples, samples[1:]), 1):
        for left, right, lp, rp, *_ in LINKS:
            interface, peer = f'{left}-eth{lp}', f'{right}-eth{rp}'
            namespace = INTERFACES[interface]
            first, last = previous[namespace], current[namespace]
            row = {'link_name': f'{left}-{right}', 'interface': interface, 'window_index': index,
                   'capacity_mbps': rates[interface], 'window_start_utc': first.get('utc'),
                   'window_end_utc': last.get('utc'), 'window_start_mono_ns': first.get('monotonic_ns'),
                   'window_end_mono_ns': last.get('monotonic_ns'), 'window_s': None, 'value_status': 'missing',
                   'tx_mbps': None, 'rx_mbps': None, 'tx_dropped_pkts': None, 'rx_dropped_pkts': None}
            one, two = first.get('monotonic_ns'), last.get('monotonic_ns')
            if one is not None and two is not None:
                if one < start_ns or two > end_ns:
                    continue
                row['window_s'] = (two - one) / INTERVAL_NS
                before = first['ports'].get(interface)
                after = last['ports'].get(interface)
                if not 0 < two - one <= MAX_WINDOW_NS or max(first['read_ns'], last['read_ns']) > MAX_READ_NS:
                    row['value_status'] = 'invalid'
                elif before and after:
                    update_from_counters(row, before, after)
                    if row['value_status'] == 'ok':
                        # Traffic received here was queued, and possibly dropped, by the other end.
                        add_queue_drops(row, 'tx', before, after)
                        far = INTERFACES[peer]
                        add_queue_drops(row, 'rx', *peer_counters(peer, (previous[far], first), (current[far], last)))
            rows.append(row)
    return rows


def peer_counters(peer, *pairs):
    """The far end's counters, or nothing unless it was read at the same times and was not recreated in between."""
    ports = []
    for theirs, ours in pairs:
        if (theirs.get('monotonic_ns') is None or abs(theirs['monotonic_ns'] - ours['monotonic_ns']) > MAX_PEER_SKEW_NS
                or theirs['read_ns'] > MAX_READ_NS or peer not in theirs['ports']):
            return {}, {}
        ports.append(theirs['ports'][peer])
    return ports if ports[0]['ifindex'] == ports[1]['ifindex'] else ({}, {})


def add_queue_drops(row, direction, before, after):
    one, two = before.get('qdisc_drops'), after.get('qdisc_drops')
    if one is None or two is None or two < one:
        row[f'{direction}_dropped_pkts'] = None  # unknown is not zero
    else:
        row[f'{direction}_dropped_pkts'] += two - one


def update_from_counters(row, before, after):
    try:
        stats_before = before.get('stats64', before.get('stats'))
        stats_after = after.get('stats64', after.get('stats'))
        delta = {direction: {field: stats_after[direction][field] - stats_before[direction][field] for field in FIELDS}
                 for direction in ('tx', 'rx')}
    except (KeyError, TypeError):
        return
    if before['ifindex'] != after['ifindex'] or any(n < 0 for direction in delta.values() for n in direction.values()):
        row['value_status'] = 'counter_reset'
        return
    row['value_status'] = 'ok'
    row['counter_delta'] = delta
    for direction, values in delta.items():
        row[f'{direction}_mbps'] = values['bytes'] * 8 / row['window_s'] / 1e6
        row[f'{direction}_dropped_pkts'] = values['dropped']
