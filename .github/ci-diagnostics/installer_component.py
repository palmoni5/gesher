"""Fork-only installer compiler diagnostic using one explicit older producer.

This does not qualify an installed runtime, authenticate an old runtime as the
consumer's source, or create a canonical installer receipt. All GITHUB_* values
remain those of this actual component execution.
"""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/ci'))
import artifact_receipt as receipts

PRODUCER = dict(repo='palmoni5/gesher', repo_id='1478198422',
                head_repo='1478198422', run_id='46927162342', attempt='1',
                head='2e1b0d8644aee01c5222ded5be8637f6c099b5c3',
                checkout='2e1b0d8644aee01c5222ded5be8637f6c099b5c3', workflow='ci')
MANIFEST = 'tools/ci/package_artifacts.json'
# All code used for source/attempt/job/archive/member acceptance and assembly
# must be byte-equivalent to that exact producer's committed policy.
UNCHANGED = (MANIFEST, 'tools/ci/artifact_receipt.py',
             'tools/ci/artifact_candidates.py', 'tools/ci/github_read.py',
             'tools/ci/github_jobs.py', 'tools/ci/receipt_identity.py',
             'tools/surface/download-verified-artifact.py',
             'tools/surface/assemble-artifacts.py')


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def git(root, *args):
    return subprocess.check_output(['git', *args], cwd=root)


def committed(root, sha, relative):
    raw = (root / relative).read_bytes().replace(b'\r\n', b'\n')
    blob = git(root, 'show', f'{sha}:{relative}').replace(b'\r\n', b'\n')
    require(raw == blob, f'Checkout differs from committed {relative}')
    return blob


def receive_helper(consumer):
    # This supplier is a real build in this actual component execution. It is
    # deliberately not relabelled as a member of the older production batch.
    name = 'pr644-filesystem-helper-component'
    job = receipts.select_producer(consumer, receipts.read_jobs(consumer), 'filesystem-helper')
    endpoint = f"repos/{consumer['repo']}/actions/runs/{consumer['run_id']}/artifacts"
    item = receipts.select_supplier(consumer, receipts.read_artifacts(endpoint, name=name), name, job)
    destination = receipts.new_destination(ROOT / 'component-helper')
    receipts.download(item, destination)
    current_job = receipts.select_producer(consumer, receipts.read_jobs(consumer), 'filesystem-helper')
    current_item = receipts.select_supplier(consumer, receipts.read_artifacts(endpoint, name=name), name, current_job)
    receipts.check_run(consumer)
    require(receipts.supplier_identity((job, item)) == receipts.supplier_identity((current_job, current_item)),
            'Real helper supplier identity changed during download')
    expected = ['filesystem-helper-provenance.json', 'gesher-filesystem-host.exe',
                'native_network_policy_test.exe', 'compiler_admission_test.exe', 'private_data_migration_test.exe',
                'package_resources_broker_test.exe']
    require(sorted(path.name for path in destination.iterdir()) == sorted(expected), 'Unexpected component archive members')
    from filesystem_helper import source_proof, digest
    provenance = json.loads((destination / 'filesystem-helper-provenance.json').read_text())
    executable = destination / 'gesher-filesystem-host.exe'
    require(provenance['context'] == consumer and provenance['source_proof'] == source_proof(consumer)
            and provenance['executable_sha256'] == digest(executable)
            and provenance['executable_size'] == executable.stat().st_size, 'Helper source/byte proof mismatch')
    require(set(provenance['executables']) == set(expected) - {'filesystem-helper-provenance.json'},
            'Unexpected executable provenance members')
    for name, metadata in provenance['executables'].items():
        file = destination / name
        require(metadata == dict(sha256=digest(file), size=file.stat().st_size), 'Component executable bytes mismatch')
    receipts.receipt(consumer, item, job)
    return dict(supplier=receipts.supplier_identity((job, item)), provenance=provenance)


def main():
    require(os.environ.get('GITHUB_ACTIONS') == 'true'
            and os.environ.get('GITHUB_REPOSITORY') == PRODUCER['repo']
            and os.environ.get('GITHUB_REPOSITORY_ID') == PRODUCER['repo_id']
            and os.environ.get('GITHUB_EVENT_NAME') == 'workflow_dispatch'
            and os.environ.get('GITHUB_REF', '').startswith('refs/heads/codex/ci-pr644-')
            and os.environ.get('GITHUB_WORKFLOW') == 'pr644-installer-component'
            and os.environ.get('GITHUB_JOB') == 'installer-component',
            'This is only the explicitly scoped personal-fork component diagnostic')
    require(Path.cwd().resolve() == ROOT, 'Execute from the actual consumer checkout')
    consumer = receipts.context()
    receipts.check_run(consumer)
    require(consumer['run_id'] != PRODUCER['run_id'], 'Consumer is not a separate execution')
    require(not git(ROOT, 'status', '--porcelain', '--untracked-files=no'),
            'Consumer tracked sources changed')
    producer_root = ROOT / 'producer-source'
    require(git(producer_root, 'rev-parse', 'HEAD').decode().strip() == PRODUCER['checkout']
            and not git(producer_root, 'status', '--porcelain', '--untracked-files=no'),
            'Secondary producer checkout differs from its exact source')
    policy = {}
    for relative in UNCHANGED:
        previous = committed(producer_root, PRODUCER['checkout'], relative)
        require(previous == committed(ROOT, consumer['checkout'], relative),
                f'Acceptance or assembly policy changed: {relative}')
        policy[relative] = hashlib.sha256(previous).hexdigest()
    raw_manifest = committed(producer_root, PRODUCER['checkout'], MANIFEST)
    specs = receipts.batch_manifest(raw_manifest)
    specs.append(dict(name='filesystem-tools', producer='exec / exec', destination='filesystem_tools'))
    # Validate the combined fixed specification with the unchanged parser too.
    specs = receipts.batch_manifest(json.dumps(specs))
    run = receipts.get_json(f"repos/{PRODUCER['repo']}/actions/runs/{PRODUCER['run_id']}")
    require(run.get('path') == '.github/workflows/ci.yml'
            and run.get('event') == 'workflow_dispatch' and run.get('status') == 'completed',
            'Retained producer is not the completed requested full workflow')
    selected = receipts.batch_snapshot(PRODUCER, specs)
    destination = receipts.new_destination(ROOT / 'component-suppliers')
    with tempfile.TemporaryDirectory(prefix='component-stage-', dir=ROOT) as temporary:
        staging = Path(temporary) / 'artifacts'
        staging.mkdir()
        for spec in specs:
            receipts.download(selected[spec['name']][1], staging / spec['destination'])
        current = receipts.batch_snapshot(PRODUCER, specs, revalidate=True)
        require(all(receipts.supplier_identity(selected[name]) == receipts.supplier_identity(current[name])
                    for name in selected), 'Retained supplier identity changed during download')
        receipts.check_run(consumer)
        receipts.check_checkout(consumer)
        require(git(producer_root, 'rev-parse', 'HEAD').decode().strip() == PRODUCER['checkout'],
                'Producer checkout changed during download')
        destination.mkdir()
        os.rename(staging, destination / 'artifacts')
    evidence = dict(scope='installer compiler component only; no installed/runtime qualification',
                    consumer=consumer, producer=PRODUCER, unchanged_policy_sha256=policy,
                    producer_manifest_sha256=hashlib.sha256(raw_manifest).hexdigest(),
                    suppliers={name: receipts.supplier_identity(item) for name, item in current.items()},
                    separately_built_helper=receive_helper(consumer))
    (ROOT / 'component-context.json').write_text(json.dumps(evidence, indent=2) + '\n', encoding='utf-8')
    for spec in specs:
        job, artifact = current[spec['name']]
        receipts.receipt(PRODUCER, artifact, job)
    print('FORK_INSTALLER_COMPONENT_CONTEXT ' + json.dumps(evidence, sort_keys=True), flush=True)


if __name__ == '__main__':
    main()
