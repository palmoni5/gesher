"""Receiver-only diagnostic: fresh full native supplier plus explicitly old Java.

No component rebuild, authority-only overlay, or whole-current-runtime receipt.
All source/attempt/job/upload-window/digest/archive predicates remain canonical.
"""
import hashlib
import json
import os
from pathlib import Path
import sys

import runtime_startup as old
from runtime_startup import ROOT, SOURCE, OLD, CURRENT, RETAINED, receipts, require, git, committed, digest, save

FRESH = dict(repo='palmoni5/gesher', repo_id='1478198422', head_repo='1478198422',
             run_id='47089436977', attempt='1', workflow='ci',
             head='2468967e4dbe2cd9ab00bcf9198e689c8beeddd5',
             checkout='2468967e4dbe2cd9ab00bcf9198e689c8beeddd5')
FORK_ONLY = {
    '.github/ci-diagnostics/canonical-catalog.json': '88ffdac9f721cc0e07210384a02f0eae2d1e88e487e03b46e25c27d3e13149a6',
    '.github/ci-diagnostics/catalog_version.py': '87a5783e3058ab2a686601ae7e1b0cfa2c120a65eb148d2512980f7866c8f8f3',
    '.github/workflows/ci.yml': '4088b8a1e6947afa128dca3a8095b9c54c9f184530422c50ba5750c540ceeaba',
    '.github/workflows/framework.yml': '8764dcfcb944dabaf999204c4a0ed9c45d31729442826845650b2c6dd73173d1',
    'tools/ci/test_cache_policy.py': '2f0c7d15572f385cc1cbab93ad3581bbcfb2fa1bd37689afd7d5f964ef1a51b5',
}
NATIVE = ROOT / 'retained-suppliers/windows_x64'
REQUIRED = ('gesher-usb-authority.exe', 'binderd.exe', 'dalvikvm.exe', 'native_network_policy_test.exe',
            'binder_protected_admission_test.exe', 'private_system_view_acl_test.exe',
            'raw_dns_probe.exe', 'raw_dns_transport_test.exe')


def native_selection():
    receipts.check_run(FRESH)
    run = receipts.get_json(f'repos/{FRESH["repo"]}/actions/runs/{FRESH["run_id"]}/attempts/1')
    require(receipts.exact_run(run, FRESH['run_id'], '1', FRESH['head'], FRESH['repo_id'],
            FRESH['head_repo'], FRESH['repo']) and run['path'] == '.github/workflows/ci.yml'
            and run['event'] == 'workflow_dispatch', 'Wrong fresh native run identity')
    job = receipts.select_producer(FRESH, receipts.read_jobs(FRESH), 'build')
    require(job['id'] == 144194253153, 'Wrong actual successful fresh native producer')
    require(any(step.get('conclusion') == 'success' and 'upload' in step.get('name', '').lower()
                for step in job.get('steps', [])), 'Fresh producer did not upload successfully')
    inventory = receipts.read_artifacts(f'repos/{FRESH["repo"]}/actions/runs/{FRESH["run_id"]}/artifacts')
    return job, receipts.select_supplier(FRESH, inventory, 'windows-x64', job, total_count_max=500)


def files():
    require(NATIVE.is_dir() and not NATIVE.is_symlink(), 'Missing fresh native artifact')
    result = {}
    for path in NATIVE.rglob('*'):
        require(not path.is_symlink() and not (hasattr(path, 'is_junction') and path.is_junction()), 'Linked native member')
        if path.is_file():
            result[path.relative_to(NATIVE).as_posix()] = dict(sha256=digest(path), size=path.stat().st_size)
    require(set(REQUIRED) <= set(result), 'Fresh native supplier lacks actual runtime/fixture executables')
    return result


def tree(checkout, revision):
    result = {}
    for entry in git(checkout, 'ls-tree', '-rz', '--full-tree', revision).split(b'\0'):
        if entry:
            metadata, name = entry.split(b'\t', 1)
            result[name.decode('utf-8')] = metadata.decode('ascii')
    return result


def stage_current(context):
    require(os.environ['GITHUB_JOB'] == 'runtime', 'Wrong receiver job')
    checkout = ROOT / 'native-producer-source'
    require(git(checkout, 'rev-parse', 'HEAD').decode().strip() == FRESH['checkout']
            and not git(checkout, 'status', '--porcelain', '--untracked-files=no'), 'Wrong/modified fresh producer source')
    fresh_tree, source_tree, old_tree = tree(checkout, FRESH['checkout']), tree(SOURCE, CURRENT), tree(OLD, RETAINED)
    changed = {name for name in fresh_tree.keys() | source_tree.keys() if fresh_tree.get(name) != source_tree.get(name)}
    require(changed == set(FORK_ONLY), 'Fresh native differs from installer source outside exact fork adapters')
    for path, expected in FORK_ONLY.items():
        require(hashlib.sha256(committed(checkout, FRESH['checkout'], path)).hexdigest() == expected,
                'Reviewed fork adapter bytes changed: ' + path)
    retained_roots = ('app', 'aosp.lock')
    for prefix in retained_roots:
        select = lambda entries: {name: value for name, value in entries.items() if name == prefix or name.startswith(prefix + '/')}
        require(select(source_tree) and select(source_tree) == select(old_tree), 'Retained source changed: ' + prefix)
    for path in old.UNCHANGED:
        require(committed(checkout, FRESH['checkout'], path) == committed(OLD, RETAINED, path),
                'Fresh producer acceptance policy changed: ' + path)
    selected = native_selection()
    receipts.download(selected[1], NATIVE)
    inventory = files()
    identity = list(receipts.supplier_identity(selected))
    require(identity == list(receipts.supplier_identity(native_selection())), 'Fresh supplier changed during transfer')
    receipts.receipt(FRESH, selected[1], selected[0])
    receipts.check_run(context)
    receipts.check_checkout(context)
    save('startup-current-component-context.json', dict(
        scope='Entire fresh native supplier; retained Java/boot are not current runtime qualification',
        consumer=context, native_context=FRESH, native_supplier=identity, native_files=inventory,
        installer_source=CURRENT, fork_only_sha256=FORK_ONLY,
        unchanged_retained_source_roots=list(retained_roots),
        framework_build_recipe_changed=source_tree.get('tools/framework/build.py') != old_tree.get('tools/framework/build.py')))


def revalidate(context):
    evidence = json.loads((ROOT / 'startup-current-component-context.json').read_text())
    require(evidence['consumer'] == context and evidence['native_context'] == FRESH
            and evidence['installer_source'] == CURRENT and evidence['native_files'] == files(), 'Fresh context/bytes changed')
    require(evidence['native_supplier'] == list(receipts.supplier_identity(native_selection())), 'Fresh supplier identity changed')
    return evidence


def stage_historical(context):
    evidence = revalidate(context)
    specs = receipts.batch_manifest(committed(OLD, RETAINED, 'tools/ci/package_artifacts.json'))
    specs = [spec for spec in specs if spec['name'] != 'windows-x64']
    specs.append(dict(name='filesystem-tools', producer='exec / exec', destination='filesystem_tools'))
    require({spec['name'] for spec in specs} == set(old.ATTEMPTS) - {'windows-x64'}, 'Historical role inventory changed')
    contexts, suppliers = {}, {}
    for attempt in (1, 2):
        original = old.historical(attempt)
        subset = [spec for spec in specs if old.ATTEMPTS[spec['name']] == attempt]
        selected = old.select(original, subset)
        for spec in subset:
            receipts.download(selected[spec['name']][1], ROOT / 'retained-suppliers' / spec['destination'])
        again = old.select(old.historical(attempt), subset)
        require(all(receipts.supplier_identity(value) == receipts.supplier_identity(again[name])
                    for name, value in selected.items()), 'Historical supplier changed during transfer')
        for name, value in selected.items():
            contexts[name], suppliers[name] = original, list(receipts.supplier_identity(value))
            receipts.receipt(original, value[1], value[0])
    require(revalidate(context) == evidence, 'Fresh native changed during historical acquisition')
    receipts.check_run(context)
    receipts.check_checkout(context)
    save('startup-component-context.json', dict(scope='MIXED fresh full native plus explicitly retained Java/boot/other suppliers',
        consumer=context, fresh_native=evidence, retained_contexts=contexts, retained_suppliers=suppliers))


def verify_assembly(context):
    evidence = revalidate(context)
    ledger = json.loads((ROOT / 'retained-owners.json').read_text())
    for name, metadata in evidence['native_files'].items():
        target = ROOT / 'dist' / name
        require(target.is_file() and not target.is_symlink()
                and metadata == dict(sha256=digest(target), size=target.stat().st_size)
                and ledger[name.casefold()] == dict(path=name, owner='windows_x64'), 'Fresh native assembly mismatch: ' + name)
    save('startup-fresh-native-assembly.json', dict(consumer=context, native_context=FRESH,
        scope='Fresh native byte/owner check only; retained Java and boot remain old', members=len(evidence['native_files'])))


if __name__ == '__main__':
    require(len(sys.argv) == 2 and sys.argv[1] in ('stage-current', 'stage-historical', 'verify-assembly'), 'Wrong receiver phase')
    globals()[sys.argv[1].replace('-', '_')](old.base())
