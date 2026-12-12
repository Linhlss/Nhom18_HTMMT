"""Validate TCP capture evidence for the QA path check."""
import re
import subprocess

INTERFACES = ('spine1-eth1', 'spine2-eth1')
CLIENTS = {'10.18.1.10', '10.18.2.10'}
PACKET_LIMIT = 2500
FLOW = re.compile(r'IP (\S+)\.(\d+) > (\S+)\.(\d+):')


def read_capture(path, returncode, log):
    """Accept timed-out captures only if tcpdump started, flushed and recorded a readable file."""
    captured = re.search(r'^(\d+) packets? captured$', log, re.MULTILINE)
    dropped = re.search(r'^(\d+) packets? dropped by kernel$', log, re.MULTILINE)
    if (returncode not in (0, 124) or 'listening on ' not in log or not captured
            or not dropped or int(dropped[1]) != 0 or not path.is_file()
            or (returncode == 0 and int(captured[1]) != PACKET_LIMIT)):
        raise RuntimeError(f'{path}: capture did not finish cleanly: {log.strip()}')
    decoded = subprocess.run(['tcpdump', '-n', '-r', str(path), 'tcp', 'port', '8000'],
                             capture_output=True, text=True, check=True, timeout=10)
    counts = {}
    for line in decoded.stdout.splitlines():
        match = FLOW.search(line)
        if match:
            source, _, destination, end_port = match.groups()
            side = (f'{source} -> {destination} (port 8000)' if end_port == '8000'
                    else f'{source} (port 8000) -> {destination}')
            counts[side] = counts.get(side, 0) + 1
    if sum(counts.values()) != int(captured[1]):
        raise RuntimeError(f'{path}: decoded packet count differs from tcpdump capture statistics')
    return counts


def matches_profile(entries, profile):
    if len(entries) != len(INTERFACES) or {entry['interface'] for entry in entries} != set(INTERFACES):
        return False
    clients = {}
    for entry in entries:
        clients[entry['interface']] = {
            address for side in entry['packet_count_by_direction'] for address in side.split() if address in CLIENTS
        }
    if profile == 'A':
        return clients[INTERFACES[0]] == CLIENTS and not any(
            entry['packet_count_by_direction'] for entry in entries if entry['interface'] == INTERFACES[1])
    return profile == 'B' and clients == {INTERFACES[0]: {'10.18.1.10'}, INTERFACES[1]: {'10.18.2.10'}}
