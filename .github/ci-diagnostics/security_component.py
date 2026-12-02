"""Fork-only real Windows security execution; no older runtime acquisition."""
import hashlib
import json
import os
import platform
from pathlib import Path

from installer_component import (ROOT, PRODUCER, UNCHANGED, committed, git,
                                 receipts, receive_helper, require)


def main():
    require(os.environ.get('GITHUB_ACTIONS') == 'true'
            and os.environ.get('GITHUB_REPOSITORY') == PRODUCER['repo']
            and os.environ.get('GITHUB_REPOSITORY_ID') == PRODUCER['repo_id']
            and os.environ.get('GITHUB_EVENT_NAME') == 'workflow_dispatch'
            and os.environ.get('GITHUB_REF', '').startswith('refs/heads/codex/ci-pr644-')
            and os.environ.get('GITHUB_WORKFLOW') == 'pr644-installer-component'
            and os.environ.get('GITHUB_JOB') == 'security-native',
            'Only the explicit personal-fork Windows security diagnostic')
    require(Path.cwd().resolve() == ROOT, 'Execute from the actual consumer checkout')
    consumer = receipts.context()
    receipts.check_run(consumer)
    receipts.check_checkout(consumer)
    require(consumer['run_id'] != PRODUCER['run_id'], 'Security consumer is a distinct actual execution')
    require(not git(ROOT, 'status', '--porcelain', '--untracked-files=no'), 'Modified consumer sources')
    old = ROOT / 'producer-source'
    require(git(old, 'rev-parse', 'HEAD').decode().strip() == PRODUCER['checkout']
            and not git(old, 'status', '--porcelain', '--untracked-files=no'),
            'Wrong or modified secondary producer source')
    policy = {}
    for relative in UNCHANGED:
        previous = committed(old, PRODUCER['checkout'], relative)
        require(previous == committed(ROOT, consumer['checkout'], relative),
                'Receipt/acceptance policy changed: ' + relative)
        policy[relative] = hashlib.sha256(previous).hexdigest()
    helper = receive_helper(consumer)
    receipts.check_run(consumer)
    receipts.check_checkout(consumer)
    evidence = dict(scope='actual Windows security fixtures only; no older runtime or installer qualification',
                    kernel_version=platform.version(), operating_system=platform.system(),
                    consumer=consumer, unchanged_policy_sha256=policy, separately_built_helper=helper)
    (ROOT / 'security-component-context.json').write_text(json.dumps(evidence, indent=2) + '\n', encoding='utf-8')
    print('FORK_SECURITY_COMPONENT_CONTEXT ' + json.dumps(evidence, sort_keys=True), flush=True)


if __name__ == '__main__':
    main()
