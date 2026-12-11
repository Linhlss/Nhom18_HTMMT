#!/usr/bin/env python3
"""Real OVS: the deletion must be refused when a checked bridge was replaced or changed in between.

    sudo python3 -B scripts/qa/bridge_race.py

Stop the testbed first. The script stops at once when any bridge exists, and deletes only the bridges it made.
"""
import argparse, sys
from pathlib import Path
argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter).parse_args()
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from topology import runtime
from topology.model import SWITCHES
real, vs = runtime.ovsdb, lambda *a: runtime.run(['ovs-vsctl', *a]).stdout.strip()
if vs('list-br'):
    sys.exit('Bridges exist. Stop the testbed first.')
SESSION = '0123456789abcdef'
def make(name, owner=SESSION):
    vs('add-br', name, '--', 'set', 'bridge', name, 'fail_mode=secure', f'other_config:datapath-id={SWITCHES.index(name)+1:016x}',
       *([f'external_ids:nhom18-session={owner}'] if owner else []))
def uuids(): return {n: vs('get', 'bridge', n, '_uuid') for n in vs('list-br').split()}
def replace(): vs('del-br', 'spine2'); make('spine2', None)
def relabel(): vs('remove', 'bridge', 'spine2', 'external_ids', 'nhom18-session')
def port(): vs('add-port', 'spine2', 'other0', '--', 'set', 'interface', 'other0', 'type=internal')
def gone(): vs('del-br', 'spine2')
ok = True
try:
    for change in (None, replace, relabel, port, gone):
        for n in SWITCHES: make(n)
        def hooked(*ops):
            if change and ops[-1]['op'] == 'mutate':
                change(); hooked.after = uuids()
            return real(*ops)
        runtime.ovsdb = hooked
        try:
            out = f'deleted {runtime.remove_dead_bridges()}'
        except RuntimeError as e:
            out = f'refused: {e}'
        left = uuids()
        good = (left == {} and out.startswith('deleted')) if change is None else (out.startswith('refused') and left == hooked.after)
        ok &= good
        print('PASS' if good else 'FAIL', change.__name__ if change else 'unchanged', '|', out[:150], '| left', sorted(left))
        for n in left: vs('del-br', n)
finally:
    for n in vs('list-br').split():
        if n in SWITCHES: vs('del-br', n)
print('left over:', vs('list-br') or 'none'); sys.exit(0 if ok else 1)
