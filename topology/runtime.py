"""Linux-only Mininet lifecycle and operator-approved profile transactions."""
import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import tempfile
import threading
import time

from topology.model import (ADDRESSES, ENDPOINTS, HOSTS, IPS, LINKS, ROOT,
                            ROUTES, SWITCHES, config_hash, flow_rules, flow_signature)


def utc():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def run(argv, check=True, timeout=15):
    p = subprocess.run(argv, capture_output=True, text=True, timeout=timeout)
    if check and p.returncode:
        raise RuntimeError(f'{argv!r}: exit {p.returncode}: {p.stderr.strip()} {p.stdout.strip()}')
    return p


# Written on every bridge in the same OVS transaction which creates it. A bridge's name, DPID and ports
# can coincide with another lab's, so only this mark shows that a leftover bridge is ours to delete.
OWNER_KEY = 'nhom18-session'


def interface_exists(name):
    result = run(['ip', 'link', 'show', name], check=False)
    if result.returncode == 0:
        return True
    if 'does not exist' in result.stderr:
        return False
    raise RuntimeError(f'Cannot tell whether interface {name} exists: {result.stderr.strip()}')


BRIDGE_COLUMNS = ('name', 'external_ids', 'other_config', 'fail_mode', 'ports')


def ovsdb(*operations):
    """Run one atomic OVSDB transaction. ovsdb-client exits 0 even when the database refused it."""
    argv = ['ovsdb-client', '--timeout=10', 'transact', json.dumps(['Open_vSwitch', *operations])]
    results = json.loads(run(argv).stdout)
    errors = [item.get('details') or item['error'] for item in results if item and 'error' in item]
    if errors or len(results) < len(operations):
        raise RuntimeError(f'Open vSwitch refused the transaction: {errors or results}')
    return results


def ovsdb_items(value):
    """Elements of an OVSDB set; a set of one element is sent as the bare element."""
    return value[1] if isinstance(value, list) and value[0] == 'set' else [value]


def remove_dead_bridges():
    """Delete this project's bridges left in the OVS database by an abrupt VM shutdown.

    The caller holds the runtime owner lock, so no live project daemon owns them. Every bridge must carry
    the mark of one earlier session, match this topology and have lost all its interfaces; otherwise
    nothing is deleted and the operator has to inspect it. The deletion names the checked records by UUID and
    is refused by the database if any of them changed, so a bridge made meanwhile under the same name survives.
    """
    bridges, ports = (result['rows'] for result in ovsdb(
        {'op': 'select', 'table': 'Bridge', 'where': [], 'columns': ['_uuid', *BRIDGE_COLUMNS]},
        {'op': 'select', 'table': 'Port', 'where': [], 'columns': ['_uuid', 'name']}))
    port_names = {row['_uuid'][1]: row['name'] for row in ports}
    by_name = {row['name']: row for row in bridges}
    found = [name for name in SWITCHES if name in by_name]
    if not found:
        return []
    sessions = set()
    for name in found:
        row = by_name[name]
        expected_ports = {f'{node}-eth{port}' for left, right, lp, rp, *_ in LINKS
                          for node, port in ((left, lp), (right, rp)) if node == name}
        owner = dict(row['external_ids'][1]).get(OWNER_KEY, '')
        if not re.fullmatch(r'[0-9a-f]{16}', owner):
            raise RuntimeError(f'Bridge {name} already exists without the mark of a Nhom18 session, so it is not deleted. '
                               f'Inspect it with: sudo ovs-vsctl list bridge {name}. If it is yours and unused, '
                               f'delete it with: sudo ovs-vsctl del-br {name}')
        sessions.add(owner)
        # A bridge's own internal port carries the bridge's name.
        own_ports = {port_names.get(uuid) for _, uuid in ovsdb_items(row['ports'])} - {name}
        if dict(row['other_config'][1]).get('datapath-id') != f'{SWITCHES.index(name) + 1:016x}' \
                or row['fail_mode'] != 'secure' or not own_ports <= expected_ports:
            raise RuntimeError(f'Bridge {name} already exists and does not belong to this project; '
                               'inspect its owner before starting')
        alive = sorted(port for port in expected_ports if interface_exists(port))
        if alive:
            raise RuntimeError(f'Bridge {name} still has live interfaces {alive}; another testbed may be running. '
                               'If none is, restart the VM and start again')
    if len(sessions) != 1:
        raise RuntimeError(f'Bridges {found} belong to different sessions {sorted(sessions)}; inspect them before starting')
    checked = [by_name[name] for name in found]
    try:
        ovsdb(*({'op': 'wait', 'table': 'Bridge', 'where': [['_uuid', '==', row['_uuid']]], 'columns': list(BRIDGE_COLUMNS),
                 'until': '==', 'rows': [{column: row[column] for column in BRIDGE_COLUMNS}], 'timeout': 0} for row in checked),
              {'op': 'mutate', 'table': 'Open_vSwitch', 'where': [],
               'mutations': [['bridges', 'delete', ['set', [row['_uuid'] for row in checked]]]]})
    except RuntimeError as error:
        raise RuntimeError(f'Bridges {found} changed while they were being checked, so none was deleted; '
                           f'start again ({error})') from error
    return found


class Network:
    def __init__(self, runtime_dir):
        self.directory = Path(runtime_dir)
        self.net = None
        self.profile = None
        self.lock = threading.RLock()
        self.active_commands = 0
        self.procs = set()
        self.proc_lock = threading.Lock()
        self.session_id = os.urandom(8).hex()
        self.created = utc()
        self.owns = False

    def host_run(self, host, argv, timeout=15):
        if host not in HOSTS:
            raise ValueError('Unknown host')
        node = self.net[host]
        # Python creates the process group. Do not also ask mnexec -d to detach:
        # a second setsid can fork and lose the actual command's failure status.
        p = node.popen(argv, mncmd=['mnexec', '-a', str(node.pid)],
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       text=True, start_new_session=True, cwd=str(ROOT))
        with self.proc_lock:
            self.procs.add(p)
        try:
            out, err = p.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL)
            out, err = p.communicate()
            raise RuntimeError(f'Command timed out on {host}: {argv!r}')
        finally:
            with self.proc_lock:
                self.procs.discard(p)
        return {'returncode': p.returncode, 'stdout': out[-2_000_000:], 'stderr': err[-2_000_000:]}

    def host_checked(self, host, argv):
        result = self.host_run(host, argv)
        if result['returncode']:
            raise RuntimeError(f'{host}: {argv!r}: {result}')
        return result['stdout']

    def start(self, profile):
        from mininet.net import Mininet
        from mininet.node import OVSSwitch
        from mininet.link import TCLink
        from mininet.log import setLogLevel
        setLogLevel('warning')
        # A collision is an error: never invoke global mn -c on another testbed.
        # Only dead bridges marked by an earlier session are removed, e.g. after the VM lost power.
        removed = remove_dead_bridges()
        if removed:
            print(json.dumps({'utc': utc(), 'event': 'dead_bridges_removed', 'bridges': removed}), flush=True)
        for left, right, lp, rp, *_ in LINKS:
            for name in (f'{left}-eth{lp}', f'{right}-eth{rp}'):
                if interface_exists(name):
                    raise RuntimeError(f'Interface collision: {name}')
        session_id = self.session_id

        class OwnedSwitch(OVSSwitch):
            def bridgeOpts(self):
                return super().bridgeOpts() + f' external_ids:{OWNER_KEY}={session_id}'

        self.net = Mininet(controller=None, switch=OwnedSwitch, link=TCLink, build=False,
                           autoSetMacs=False)
        self.owns = True
        for i, name in enumerate(HOSTS, 1):
            self.net.addHost(name, ip=None, mac=f'02:18:00:00:00:{i:02x}')
        for i, name in enumerate(SWITCHES, 1):
            self.net.addSwitch(name, dpid=f'{i:016x}', protocols='OpenFlow13',
                               failMode='secure', inband=False)
        for left, right, lp, rp, bw, delay, queue in LINKS:
            self.net.addLink(left, right, port1=lp, port2=rp, bw=bw, delay=delay,
                             max_queue_size=queue, use_htb=True)
        self.net.build()
        self.net.start()
        for name in SWITCHES:
            mark = run(['ovs-vsctl', '--timeout=10', '--if-exists', 'get', 'bridge', name, f'external_ids:{OWNER_KEY}'])
            if mark.stdout.strip().strip('"') != session_id:
                raise RuntimeError(f'Bridge {name} was created without this session\'s ownership mark')
        for host, addresses in ADDRESSES.items():
            for intf, ip in addresses:
                self.host_checked(host, ['ip', 'addr', 'flush', 'dev', intf])
                self.host_checked(host, ['ip', 'addr', 'add', ip, 'dev', intf])
                self.host_checked(host, ['ip', 'link', 'set', intf, 'up'])
            for route in ROUTES[host]:
                self.host_checked(host, ['ip', 'route', 'replace', *route.split()])
        for host in ('gw', 'fw'):
            self.host_checked(host, ['sysctl', '-qw', 'net.ipv4.ip_forward=1'])
        self.configure_firewall()
        self.install(profile)
        self.profile = profile
        verification = self.verify()
        if not verification['success']:
            raise RuntimeError(f'Start verification failed: {verification}')
        self.save_state()

    def configure_firewall(self):
        commands = [
            ['iptables', '-P', 'FORWARD', 'DROP'],
            ['iptables', '-F', 'FORWARD'],
            ['iptables', '-A', 'FORWARD', '-m', 'conntrack', '--ctstate', 'INVALID', '-j', 'DROP'],
            ['iptables', '-A', 'FORWARD', '-m', 'conntrack', '--ctstate', 'ESTABLISHED,RELATED', '-j', 'ACCEPT'],
        ]
        for subnet in ('10.18.1.0/24', '10.18.2.0/24'):
            commands += [
                ['iptables', '-A', 'FORWARD', '-s', subnet, '-d', '10.18.3.0/24', '-p', 'icmp', '-j', 'ACCEPT'],
                ['iptables', '-A', 'FORWARD', '-s', '10.18.3.0/24', '-d', subnet, '-p', 'icmp', '-j', 'ACCEPT'],
                ['iptables', '-A', 'FORWARD', '-s', subnet, '-d', '10.18.3.0/24', '-p', 'tcp',
                 '-m', 'multiport', '--dports', '8000,5201:5208', '-m', 'conntrack', '--ctstate', 'NEW', '-j', 'ACCEPT'],
            ]
        commands.append(['iptables', '-A', 'FORWARD', '-j', 'DROP'])
        for command in commands:
            self.host_checked('fw', command)

    def dumps(self):
        return {s: run(['ovs-ofctl', '-O', 'OpenFlow13', 'dump-flows', s]).stdout for s in SWITCHES}

    def install(self, profile):
        rules = flow_rules(profile)
        for switch in SWITCHES:
            with tempfile.NamedTemporaryFile(mode='w', prefix='n18-flows-', delete=False) as f:
                f.write('\n'.join(rules[switch]) + '\n')
                filename = f.name
            try:
                run(['ovs-ofctl', '-O', 'OpenFlow13', 'replace-flows', switch, filename])
            finally:
                Path(filename).unlink(missing_ok=True)

    def flow_problems(self, dumps):
        """Switches whose rules differ from the active profile."""
        expected = flow_rules(self.profile)
        return [f'{s}: OpenFlow rules differ from profile {self.profile}' for s in SWITCHES
                if flow_signature(dumps[s]) != flow_signature('\n'.join(expected[s]))]

    def shaping_problems(self):
        """Switch ports without their HTB rate. Host ports live in namespaces which OVS never touches."""
        problems = []
        for left, right, lp, rp, rate, *_ in LINKS:
            for node, port in ((left, lp), (right, rp)):
                if node in SWITCHES:
                    name = f'{node}-eth{port}'
                    classes = run(['tc', 'class', 'show', 'dev', name], check=False).stdout
                    if not re.search(rf'\bhtb\b.*\brate {rate}Mbit\b', classes):
                        problems.append(f'{name}: {rate} Mbit/s limit is missing')
        return problems

    def status(self):
        # An Open vSwitch restart (e.g. an automatic package update) silently erases rules and limits
        # while this process lives on, so report what the switches do rather than what was configured.
        problems = (self.flow_problems(self.dumps()) if self.profile else ['profile is unknown']) + self.shaping_problems()
        ports = {}
        for switch in SWITCHES:
            ports[switch] = run(['ovs-ofctl', '-O', 'OpenFlow13', 'show', switch]).stdout
        return {'success': True, 'session_id': self.session_id, 'created_utc': self.created,
                'profile': self.profile, 'config_hash': config_hash(self.profile) if self.profile else None,
                'hosts': list(HOSTS), 'switches': list(SWITCHES), 'endpoints': IPS,
                'addresses': ADDRESSES, 'routes': ROUTES, 'links': LINKS, 'ports': ports,
                'active_commands': self.active_commands,
                'datapath_ok': not problems, 'datapath_problems': problems}

    def save_state(self):
        temp = self.directory / 'state.tmp'
        temp.write_text(json.dumps(self.status(), indent=2) + '\n')
        temp.replace(self.directory / 'state.json')

    def verify(self):
        checks = []
        # Deliberate explicit pairs: switches have no IP and firewall policy is directional.
        for left in ('c1', 'c2'):
            for right in ('a1', 'a2'):
                for source, destination in ((left, right), (right, left)):
                    self.host_run(source, ['ping', '-n', '-c', '1', '-W', '2', IPS[destination]])
                    p = self.host_run(source, ['ping', '-n', '-c', '3', '-i', '0.1', '-W', '2', IPS[destination]])
                    match = re.search(r'(\d+) packets transmitted, (\d+) received,.*?([\d.]+)% packet loss', p['stdout'])
                    checks.append({'source': source, 'destination': destination, **p,
                                   'success': p['returncode'] == 0 and bool(match)
                                   and match[1] == match[2] == '3' and float(match[3]) == 0})
        flow_dump = self.dumps()
        # Verify expected rules, not just connectivity or the in-memory profile label.
        rules_ok = not self.flow_problems(flow_dump)
        shaping = self.shaping_problems()
        inventory_ok = (len(self.net.hosts) == 6 and len(self.net.switches) == 4 and len(self.net.links) == 10)
        return {'success': rules_ok and inventory_ok and not shaping and all(c['success'] for c in checks),
                'profile': self.profile, 'rules_ok': rules_ok, 'inventory_ok': inventory_ok,
                'shaping_ok': not shaping, 'shaping_problems': shaping,
                'pings': checks, 'flows': flow_dump}

    def apply(self, profile, decision, confirm, actor):
        # Validate before any command that can change the datapath.
        config_hash(profile)
        if decision not in ('apply', 'ignore'):
            raise ValueError('decision must be apply or ignore')
        if decision == 'apply' and confirm is not True:
            raise ValueError('Apply requires explicit --confirm / confirmed=true')
        if decision == 'apply' and self.active_commands:
            raise RuntimeError('Stop workload commands before changing profile; rerun at the same load afterwards')
        if decision == 'apply' and self.shaping_problems():
            # New rules alone would leave the links unlimited and make any A/B comparison meaningless.
            raise RuntimeError('Open vSwitch lost the link limits; stop and start the testbed before applying a profile')
        before = self.dumps()
        old = self.profile
        event = {'timestamp_utc': utc(), 'session_id': self.session_id, 'actor': actor,
                 'decision': decision, 'confirmed': confirm, 'old_profile': old,
                 'requested_profile': profile, 'old_config_hash': config_hash(old),
                 'requested_config_hash': config_hash(profile), 'success': False}
        try:
            if decision == 'ignore':
                after = self.dumps()
                event['success'] = all(flow_signature(before[s]) == flow_signature(after[s]) for s in SWITCHES)
                event['unchanged'] = event['success']
            else:
                self.install(profile)
                self.profile = profile
                verification = self.verify()
                event['verification'] = verification
                if not verification['success']:
                    raise RuntimeError('Post-apply forwarding verification failed')
                event['success'] = True
            event['new_profile'] = self.profile
        except Exception as error:
            event['error'] = str(error)
            if decision == 'apply':
                try:
                    self.install(old)
                    self.profile = old
                    restored = self.verify()
                    event['rollback_ok'] = restored['success']
                    if not restored['success']:
                        self.profile = None
                except Exception as rollback_error:
                    self.profile = None
                    event['rollback_ok'] = False
                    event['rollback_error'] = str(rollback_error)
            event['new_profile'] = self.profile
        event['finished_utc'] = utc()
        event['after_flows'] = self.dumps()
        with (self.directory / 'apply.jsonl').open('a') as f:
            f.write(json.dumps(event) + '\n')
        self.save_state()
        return event

    def stop(self):
        with self.proc_lock:
            for p in list(self.procs):
                try:
                    os.killpg(p.pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
        if self.net is not None and self.owns:
            self.net.stop()
            self.net = None
        leftovers = [s for s in SWITCHES if s in run(['ovs-vsctl', 'list-br']).stdout.split()]
        interfaces = []
        for left, right, lp, rp, *_ in LINKS:
            for name in (f'{left}-eth{lp}', f'{right}-eth{rp}'):
                if run(['ip', 'link', 'show', name], check=False).returncode == 0:
                    interfaces.append(name)
        return {'success': not leftovers and not interfaces, 'remaining_bridges': leftovers,
                'remaining_interfaces': interfaces}
