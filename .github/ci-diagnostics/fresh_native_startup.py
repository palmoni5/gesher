"""Receiver-only diagnostic: fresh full native supplier plus explicitly old Java.

The complete native supplier is used without executable replacement; authority_overlay.py rechecks that fact.
Neither layer produces a whole-current-runtime receipt.
All source/attempt/job/upload-window/digest/archive predicates remain canonical.
"""
import hashlib
import json
import os
from pathlib import Path
import sys

import runtime_startup as old
from runtime_startup import ROOT, SOURCE, OLD, CURRENT, RETAINED, receipts, require, git, committed, digest, save

FRESH = {'repo': 'palmoni5/gesher', 'repo_id': '1478198422', 'head_repo': '1478198422', 'run_id': '47221151211', 'attempt': '1', 'workflow': 'ci', 'head': 'fa73cdf712ac0be75f9249710aac134e34697809', 'checkout': 'fa73cdf712ac0be75f9249710aac134e34697809'}
FORK_ONLY = {'.github/ci-diagnostics/canonical-catalog.json': 'afa35c2fdde10dc115d8e3bd760e6ea1a83d54d9378fb8b7797acf7a6474f772', '.github/ci-diagnostics/catalog_version.py': 'dd09c34b888ec77a48422cbaceef324094d7a4f777dcce7c646982d16f3e4284', '.github/workflows/ci.yml': '69be5b5810acdd4bafde5e6ec854ebe766d26b85b23762639eb319805a52c7e8', '.github/workflows/framework.yml': '5aaad54077ec6f1d8e947c960c349d2cb77b569c368499688c96cd74e14ab90a', 'tools/ci/test_cache_policy.py': '2f0c7d15572f385cc1cbab93ad3581bbcfb2fa1bd37689afd7d5f964ef1a51b5'}
NATIVE = ROOT / 'retained-suppliers/windows_x64'
BROKER_DELTA = {}
AUTHORITY_DELTA = {}
INSTALLER_DELTA = {}
FIXTURE_DELTA = {}
OTHER_SOURCE_DELTA = {}
# This diagnostic intentionally retains the old Java provider/server. It can
# qualify native archive progress only, never the current Java or whole runtime.
RETAINED_JAVA = {'app/java/com/gesher/app/AndroidKeyStore.java': ('9ec9d74e7a371168ee08dff23231fa764f17c6ea7d6e16e7fa6e9d8157916abe', '18fda996d1fcd0e96a26ea142e0e7cb53820a11ddd2d9363e83d543320988653'), 'app/java/com/gesher/app/Launcher.java': ('bbc193ef0756d9c11fcfd4fd4468d8a94807f16df8c51839581050b62354e663', '14c6702164729866b1ae14dd5e1599755dbfa83b704afe8177610d395f13f0e9'), 'app/java/com/gesher/server/AccountSecretStore.java': ('4eb46b41f10ed5a24c0996dd2175bb42d07a2412d7a49e02b7c7d8b0bd38fc1f', 'b7c092b1414c6822c7ad0430441bec94f769e738b50a2565a90affcef56e7337'), 'app/java/com/gesher/server/Installer.java': ('6d56c9b7a3095b2f595de15564d1390f008e52e494c85c19d62efd8807fe61af', '275ecf47f88b35958f2652ce5907de83d3499a0f745345406e775600ee5e9699'), 'app/java/com/gesher/server/PrivateDeviceOperator.java': ('aeffa358a8221883f53e2a3c510496d5e5611babcb20bf22610211284f68cd24', '6e47cf7e2b4b73e707d3fbff7604e32d920d58863a753eb29476349bd1b86a7d'), 'app/java/com/gesher/server/SystemServer.java': ('61f856e87e9cc17f7a387b91f94aee98f7a7d4630e7751d7ad50b6b6052a1eee', '3b0b74854efd60db8122c334ed082bce59d692cd2cf870776b118ddf42a4921d')}
REQUIRED = ('gesher-usb-authority.exe', 'binderd.exe', 'dalvikvm.exe', 'native_network_policy_test.exe',
            'desktop_filesystem_host_test.exe', 'gesher-filesystem-host.exe',
            'binder_protected_admission_test.exe', 'private_system_view_acl_test.exe',
            'raw_dns_probe.exe', 'raw_dns_transport_test.exe')


def native_selection():
    receipts.check_run(FRESH)
    run = receipts.get_json(f'repos/{FRESH["repo"]}/actions/runs/{FRESH["run_id"]}/attempts/1')
    require(receipts.exact_run(run, FRESH['run_id'], '1', FRESH['head'], FRESH['repo_id'],
            FRESH['head_repo'], FRESH['repo']) and run['path'] == '.github/workflows/ci.yml'
            and run['event'] == 'workflow_dispatch', 'Wrong fresh native run identity')
    job = receipts.select_producer(FRESH, receipts.read_jobs(FRESH), 'build')
    require(job['id'] == 144663571771, 'Wrong actual successful fresh native producer')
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
    require(changed == set(FORK_ONLY) | set(AUTHORITY_DELTA) | set(BROKER_DELTA) | set(INSTALLER_DELTA) | set(FIXTURE_DELTA) | set(OTHER_SOURCE_DELTA), 'Unexpected source difference beyond exact fork adapters and disclosed authority/broker/installer/fixture and explicitly unqualified native-source deltas')
    for path, (before, after) in (AUTHORITY_DELTA | BROKER_DELTA | INSTALLER_DELTA | FIXTURE_DELTA | OTHER_SOURCE_DELTA).items():
        if before is None:
            require(path in ('tests/dex-services/gesher/services/FixtureProtectedOperator.java',
                             'patches/art/0813-explicit-checks-native-stack-reserve.patch')
                    and path not in fresh_tree, 'Unexpected newly added disclosed source')
        else:
            require(hashlib.sha256(committed(checkout, FRESH['checkout'], path)).hexdigest() == before,
                    'Original authority/source delta changed')
        require(hashlib.sha256(committed(SOURCE, CURRENT, path)).hexdigest() == after, 'Authority source delta changed')
    for path, expected in FORK_ONLY.items():
        require(hashlib.sha256(committed(checkout, FRESH['checkout'], path)).hexdigest() == expected,
                'Reviewed fork adapter bytes changed: ' + path)
    retained_roots = ('app', 'aosp.lock')
    for prefix in retained_roots:
        select = lambda entries: {name: value for name, value in entries.items() if name == prefix or name.startswith(prefix + '/')}
        current, retained = select(source_tree), select(old_tree)
        differences = {name for name in current.keys() | retained.keys() if current.get(name) != retained.get(name)}
        expected = set(RETAINED_JAVA) if prefix == 'app' else set()
        require(current and differences == expected, 'Unexpected retained source difference: ' + prefix)
        for name in differences:
            old_hash, current_hash = RETAINED_JAVA[name]
            require(hashlib.sha256(committed(OLD, RETAINED, name)).hexdigest() == old_hash
                    and hashlib.sha256(committed(SOURCE, CURRENT, name)).hexdigest() == current_hash,
                    'Retained Java delta changed: ' + name)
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
        installer_source=CURRENT, fork_only_sha256=FORK_ONLY, authority_delta_sha256=AUTHORITY_DELTA, installer_delta_sha256=INSTALLER_DELTA, fixture_delta_sha256=FIXTURE_DELTA, not_current_native_source_sha256=OTHER_SOURCE_DELTA,
        broker_delta_sha256=BROKER_DELTA,
        unchanged_retained_source_roots=['aosp.lock'],
        retained_java_differences=RETAINED_JAVA,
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
