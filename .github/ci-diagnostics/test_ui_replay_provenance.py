"""Exact UI proof comparisons across the real JSON serialization boundary."""
import copy
import json
import subprocess
import unittest
import ui_replay


class ProvenanceIdentity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Pure Git/source proof only: no fake GITHUB_* context or receipt calls.
        head = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ui_replay.ROOT, text=True).strip()
        cls.consumer = dict(repo=ui_replay.PRODUCER['repo'], repo_id=ui_replay.PRODUCER['repo_id'],
                            head_repo=ui_replay.PRODUCER['head_repo'], checkout=head, head=head,
                            run_id='46985852795', attempt='1', workflow='pr644-ui-diagnostic')
        cls.proof = ui_replay.source_proof(cls.consumer)
        cls.serialized = json.loads(json.dumps(dict(consumer=cls.consumer,
                                                   producer=ui_replay.PRODUCER,
                                                   source_proof=cls.proof)))

    def test_real_source_proof_survives_json_roundtrip_exactly(self):
        self.assertEqual(json.loads(json.dumps(self.proof)), self.proof)
        ui_replay.verify_provenance_identity(self.serialized, self.consumer)

    def test_other_consumer_run_is_rejected(self):
        changed = copy.deepcopy(self.serialized)
        changed['consumer']['run_id'] = '1'
        with self.assertRaisesRegex(RuntimeError, 'consumer provenance identity mismatch'):
            ui_replay.verify_provenance_identity(changed, self.consumer)

    def test_other_old_producer_is_rejected(self):
        changed = copy.deepcopy(self.serialized)
        changed['producer']['head'] = '0' * 40
        with self.assertRaisesRegex(RuntimeError, 'older-producer provenance identity mismatch'):
            ui_replay.verify_provenance_identity(changed, self.consumer)

    def test_compared_paths_and_blob_evidence_are_not_normalized_away(self):
        mutations = []
        changed = copy.deepcopy(self.serialized)
        changed['source_proof']['compared_paths'].append('unexpected/source')
        mutations.append(changed)
        changed = copy.deepcopy(self.serialized)
        first = next(iter(changed['source_proof']['intended_differences'].values()))
        first['new'] = '0' * 64
        mutations.append(changed)
        changed = copy.deepcopy(self.serialized)
        policy = changed['source_proof']['unchanged_policy_sha256']
        policy[next(iter(policy))] = '0' * 64
        mutations.append(changed)
        for changed in mutations:
            with self.subTest(proof=changed['source_proof']), self.assertRaisesRegex(RuntimeError, 'Java source proof mismatch'):
                ui_replay.verify_provenance_identity(changed, self.consumer)


if __name__ == '__main__':
    unittest.main()
