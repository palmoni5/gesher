"""Isolated files exercise explicit older-VM identity and byte rejection."""
import json
from pathlib import Path
import shutil
import tempfile
import unittest
import ui_replay as replay


class OlderVm(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.old = Path(self.temporary.name) / 'supplier'
        self.dist = Path(self.temporary.name) / 'dist'
        self.old.mkdir()
        (self.old / 'dalvikvm.exe').write_bytes(b'isolated-not-an-executable')
        (self.old / 'dalvikvm.map').write_bytes(b'isolated-map')
        (self.old / 'another.dll').write_bytes(b'original-native-member')
        p = replay.PRODUCER
        self.role = dict(source=p['checkout'], repository=p['repo'], repository_id=p['repo_id'],
                         run=p['run_id'], attempt=p['attempt'], event='workflow_dispatch',
                         supplier_head=p['head'], head_repository_id=p['head_repo'],
                         role='production', test_hook_compiled=False, executable='dalvikvm.exe',
                         executable_sha256=replay.sha(self.old / 'dalvikvm.exe'),
                         executable_map_sha256=replay.sha(self.old / 'dalvikvm.map'), compiler={})
        self.save_role()
        shutil.copytree(self.old, self.dist)

    def save_role(self):
        (self.old / 'web3-production-role.json').write_text(json.dumps(self.role), encoding='utf-8')

    def test_explicit_older_identity_is_retained(self):
        replay.verify_old_vm(self.dist, self.old)

    def test_relabelled_consumer_identity_is_rejected(self):
        self.role['run'] = '1'
        self.save_role()
        shutil.copyfile(self.old / 'web3-production-role.json', self.dist / 'web3-production-role.json')
        with self.assertRaisesRegex(RuntimeError, 'explicit authenticated producer'):
            replay.verify_old_vm(self.dist, self.old)

    def test_assembly_cannot_change_any_native_member(self):
        for name in ('dalvikvm.exe', 'dalvikvm.map', 'another.dll', 'web3-production-role.json'):
            with self.subTest(member=name):
                target = self.dist / name
                original = target.read_bytes()
                target.write_bytes(original + b'changed')
                with self.assertRaisesRegex(RuntimeError, 'changed during assembly'):
                    replay.verify_old_vm(self.dist, self.old)
                target.write_bytes(original)

    def test_hook_is_never_accepted(self):
        (self.dist / 'dalvikvm-web3-query-test.exe').write_bytes(b'isolated-hook')
        with self.assertRaisesRegex(RuntimeError, 'Query hook present'):
            replay.verify_old_vm(self.dist, self.old)


if __name__ == '__main__':
    unittest.main()
