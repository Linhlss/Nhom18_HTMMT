#!/usr/bin/env python3
"""Check real OVS cleanup against bridge changes made during validation.

    sudo python3 -B scripts/qa/bridge_race.py

Stop the testbed first. Cleanup is scoped to the bridge UUIDs tagged by this invocation.
"""
import argparse
from pathlib import Path
import sys
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from topology import runtime
from topology.model import SWITCHES

QA_OWNER_KEY = 'nhom18-bridge-race'


def vs(*args):
    return runtime.run(['ovs-vsctl', *args]).stdout.strip()


def owned_condition(owner):
    return ['external_ids', 'includes', ['map', [[QA_OWNER_KEY, owner]]]]


def delete_owned_bridges(owner, name=None):
    """Detach only the exact owned records, checking ownership inside the deletion transaction."""
    where = [owned_condition(owner)]
    if name is not None:
        where.append(['name', '==', name])
    rows = runtime.ovsdb({'op': 'select', 'table': 'Bridge', 'where': where, 'columns': ['_uuid']})[0]['rows']
    if not rows:
        return
    guards = [{'op': 'wait', 'table': 'Bridge', 'where': [['_uuid', '==', row['_uuid']], *where],
               'columns': ['_uuid'], 'until': '==', 'rows': [row], 'timeout': 0} for row in rows]
    runtime.ovsdb(*guards, {'op': 'mutate', 'table': 'Open_vSwitch', 'where': [],
                           'mutations': [['bridges', 'delete', ['set', [row['_uuid'] for row in rows]]]]})


def main():
    argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter).parse_args()
    if vs('list-br'):
        sys.exit('Bridges exist. Stop the testbed first.')

    owner = uuid.uuid4().hex
    session = owner[:16]
    original = runtime.ovsdb

    def make(name, *, marked=True):
        vs('add-br', name, '--', 'set', 'bridge', name, 'fail_mode=secure',
           f'other_config:datapath-id={SWITCHES.index(name) + 1:016x}', f'external_ids:{QA_OWNER_KEY}={owner}',
           *([f'external_ids:{runtime.OWNER_KEY}={session}'] if marked else []))

    def uuids():
        return {row['name']: row['_uuid'][1] for row in original(
            {'op': 'select', 'table': 'Bridge', 'where': [], 'columns': ['_uuid', 'name']})[0]['rows']}

    def replace():
        delete_owned_bridges(owner, 'spine2')
        make('spine2', marked=False)

    def relabel():
        original({'op': 'mutate', 'table': 'Bridge', 'where': [['name', '==', 'spine2'], owned_condition(owner)],
                  'mutations': [['external_ids', 'delete', ['set', [runtime.OWNER_KEY]]]]})

    def port():
        name = f'q{owner[:12]}'
        original({'op': 'insert', 'table': 'Interface', 'uuid-name': 'qa_iface', 'row': {'name': name, 'type': 'internal'}},
                 {'op': 'insert', 'table': 'Port', 'uuid-name': 'qa_port',
                  'row': {'name': name, 'interfaces': ['named-uuid', 'qa_iface']}},
                 {'op': 'mutate', 'table': 'Bridge', 'where': [['name', '==', 'spine2'], owned_condition(owner)],
                  'mutations': [['ports', 'insert', ['set', [['named-uuid', 'qa_port']]]]]})

    def gone():
        delete_owned_bridges(owner, 'spine2')

    ok = True
    for change in (None, replace, relabel, port, gone):
        try:
            for name in SWITCHES:
                make(name)
            after_change = None

            def hooked(*ops):
                nonlocal after_change
                if change and ops[-1]['op'] == 'mutate':
                    runtime.ovsdb = original
                    change()
                    after_change = uuids()
                return original(*ops)

            runtime.ovsdb = hooked
            try:
                message = f'deleted {runtime.remove_dead_bridges()}'
            except RuntimeError as error:
                message = f'refused: {error}'
            left = uuids()
            passed = (left == {} and message.startswith('deleted')) if change is None else (
                message.startswith('refused') and left == after_change)
            ok &= passed
            label = change.__name__ if change else 'unchanged'
            print('PASS' if passed else 'FAIL', label, '|', message[:150], '| left', sorted(left))
        finally:
            runtime.ovsdb = original
            delete_owned_bridges(owner)
    print('left over:', vs('list-br') or 'none')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
