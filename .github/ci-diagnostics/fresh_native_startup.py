"""Receiver-only diagnostic: fresh full native supplier plus explicitly old Java.

The separately recorded one-authority overlay is applied by authority_overlay.py.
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

FRESH = dict(repo='palmoni5/gesher', repo_id='1478198422', head_repo='1478198422',
             run_id='47108794504', attempt='1', workflow='ci',
             head='840a0b6e6fafabce929613e1b191aa3b7d3facf3',
             checkout='840a0b6e6fafabce929613e1b191aa3b7d3facf3')
FORK_ONLY = {
    '.github/ci-diagnostics/canonical-catalog.json': '88ffdac9f721cc0e07210384a02f0eae2d1e88e487e03b46e25c27d3e13149a6',
    '.github/ci-diagnostics/catalog_version.py': '87a5783e3058ab2a686601ae7e1b0cfa2c120a65eb148d2512980f7866c8f8f3',
    '.github/workflows/ci.yml': '69be5b5810acdd4bafde5e6ec854ebe766d26b85b23762639eb319805a52c7e8',
    '.github/workflows/framework.yml': '8764dcfcb944dabaf999204c4a0ed9c45d31729442826845650b2c6dd73173d1',
    'tools/ci/test_cache_policy.py': '2f0c7d15572f385cc1cbab93ad3581bbcfb2fa1bd37689afd7d5f964ef1a51b5',
}
NATIVE = ROOT / 'retained-suppliers/windows_x64'
BROKER_DELTA = {'compat/binder/binderd.cc': ('8e679d4505caef2927d9bb84fbfc539bed878cac6305130ef4762e86cd6a7d57', '82a40d1f9fbd0d34edc2a282e4a368a739e8c8f6d0f92ac39f449f1709a3cc80'), 'compat/binder/package_resources_broker.h': ('25c607ff8f048cb629432ae495fda682d054ecdd23bc1e9aac319089230c4376', '2e18de53eaf82daa70f7c37f61bc41cf83dc30b122e0adb1dd8acc71337d1b04')}
AUTHORITY_DELTA = {'compat/usb_storage/protected_runtime_session.cc': ('0a39c0042ae42c22c19b67e9ff0695c1a3028e194d12cd8c7c80f64302018122', '53f37b1c5618a392b6875a0dd2398a401c5d94e0b4cf1f09cb79aa30294a3bfb'), 'compat/usb_storage/usb_authority_service.cc': ('588d7f6386876033de6d9517dbd43d12d68cc9cc34e82a7c1dd9e9c368fbf082', '6d6db96d271a999320bfca6c24dd57d93b1e2a3d34896762b6148de7640e44d6'), 'compat/usb_storage/desktop_resources.cc': ('f9666d1fe35b52873fafd7b98838469e5b4673f8a4fcd0a53fab6eb32249a4fe', 'ded8b0954ec16db086f32b54a9fff99fbd19682aab58ea832a73f6efcd67d9ac'), 'compat/usb_storage/desktop_resources.h': ('5f0c0ac80587e498479bd972e55da9a2c7609e755c54c24e9c53570667f64eee', 'b773384183e69a7a96b05e392d7d9e00e5c87663271373c5f1f1bd2af9fee8e2'), 'compat/usb_storage/authority_launch.cc': ('e8167c70c23628991c4a9924b9118111c76e1d22c2bbddcad9a243721ef3ddf3', '9ca443b2b8f6f9369a328e63544253aab2936493bb6361a51d8b54d7c82c5ebe'), 'compat/usb_storage/private_system_view.cc': ('982a017d4f273cbc542dd782880ff07e3d72a80d2a53c70e07026a943fa48776', '089c675e292fb29bee0547cbe654e722a7e7404d20d33bd3e74467a15c10add5'), 'compat/usb_storage/authority_launch.h': ('b55d9f2982771065ad2b724d17e0aed9deaa2f6a962f551474bd1ec083d6aa4d', 'fcd2d9df7b4d87438061b84ae2011446325d47d3d00da52ff79cfd00ebb5849b'), 'compat/usb_storage/private_data_migration.cc': ('7277b1f39eb718fb49ff5cb080957519789b426d2775f29520e42204b0c06b93', 'bfcd620da9b49c63d2c09b6469de1177824a5947ea44a6adc990bdd8271f4ce4'), 'compat/usb_storage/private_data_migration.h': ('d2f8c62b095b99a22f82a760efe26ef8ca7e76399bd8b089cb073ced3d724f13', 'eaaf53d702440d705b1780b822813e62a98e057fe033a322f13247860e95c514')}
INSTALLER_DELTA = {'tools/package/usb-broker-runtime-files.iss': ('6c6c9a64be4243da8dd45c1abed2f911937b065720a6bbccf0614d4bca54e8f7', '23550983ecb0cba93b11270699ef897518267ce45a3115e180826318cffa6ce8')}
FIXTURE_DELTA = {'tests/windows/shell/UsbAuthorityInstaller.ps1': ('724e9178be3cb6e8a3d88c013c770dc236cf3602436a75787e5e408cccf94e01', '1fbd174b8ee50caa6b175cc26f1410896f73d58e404184f8cba670bd9d914467'), 'tests/windows/shell/UsbAuthorityIdentityProbe.ps1': ('a9c4f546b49ed0577fede9a977bb524af50a2f98fcdaed8fb88737846a18c945', '3ee621ab453a92a22a478b59d9549577a560902392042b31001dd3046763efad')}
OTHER_SOURCE_DELTA = {'compat/accessibility/uia_client.cc': ('0cad46360be0ebebf46680e9985be5cf058885c5df48d4c63364dd11fb751ea0', '8bf1a01f34f4029261cd08d781e736b2044a1bae0642ba6e30690df0fbc1b473'), 'tests/accessibility/uia_snapshot_host.cc.in': ('772d82a6e4f857b561af2a598a3bd0c87111780e336e52a4f9e538b67e3d4907', '0f48b9f86d9bb76b74935527c57e1c4a5495174e7ad68ce82358f1dcaa39685b'), 'tests/dex-services/com/gesher/server/UnattachedSecurityDevice.java': ('83311410f700f1f71da6d3b32654e301de21ce467b2bfd9789373b0a1d40aab8', '714d14f6687b7306cd371d2b710d9fbe0628669f310ff22463d0efd3e0d81f9e'), 'compat/binder/filesystem_desktop_host.cc': ('ab9bddf87998c70c25328dae05e19f54c59da7236309349460a572701158f747', '61ca7e59a25d8601726cee2555d5bcc23d959786fdc895310bb2a6520ec6ecaf'), 'tests/native/desktop_filesystem_host_test.cc': ('2e5e2863a89ca42a3c8d62dfd9b8d23e7abed3ba71c550c5a48cabc4bf4f9166', 'b829553c25d7041bb21a63ad06a939e4403671932b2cc3e56e11b229b55cab28'), 'tests/apps/microgprobe/build.sh': ('4f97d7a77643486ca987d6b66eca4c8919c9cce9bd05da7b7e3024f95503752b', 'd8f618052a3a007ae8fe545b847f99ebe6ea7784b90bd121beda99ffdb301cac'), 'compat/webview/webview_host.cc': ('d0b0ab63ae8a99afae0b8ae3b0873fa2ac17db0af21fd6978f04f2b8482d7693', 'cc3783614f62a14e0a58df1a370413bdc95489d9318def13470cc3de637ff9ec'), 'tests/native/usb_authority_launch_test.cc': ('4af74f396427accf9339075047a512d2e40c2292ad596740b4d796d6956d37b7', '70fd02f3f174633e4de38152657bc21092ca61281eeea56f10a79ba81b62d04c'), 'compat/posix/src/signal.cc': ('8233bca79eb01d1b09751d80eac6d88d8ecc2ae88108718776c0f428b8b0042e', 'a55394c10a4fbb620066a218b78fb7e71808642ca4f6fafd6917708d38833b7f'), 'tests/native/retained_socket_fork_test.cc': ('ac70a0f9f92cea5e602503b5ec54466f1d7be698fb7b65990af34c1496b58324', '5d1b0d8658e27ef6d79a29d6934ade634cc0cc281f95866427f38580acb038c2'), 'tests/windows/run-microg-security.ps1': ('1aa0b6356f68d3e8ecb3a9939e9c81497c9d0c412d86f9f0312ec84922a553f6', '2dc7bfbdf1a52399dc41a95d435786e6a79fec4b13e7a1dacb7d5fd63ecedfee'), 'tests/dex-services/gesher/services/AccountSecurityTest.java': ('3f15b627cb0aafd2188463e7cb76197c3388f51854f42cb6e6e4517181525d7c', 'f1644dad29a505377484985780cb97e3f54598d16df8ba2790591b6fae8af798'), '.github/workflows/framework.yml': ('8764dcfcb944dabaf999204c4a0ed9c45d31729442826845650b2c6dd73173d1', '0e697fc2e973ee9b77b896fa7eb7c6ea181da752ba3284e5dcaa15f673111e08'), 'app/java/com/gesher/server/Installer.java': ('6d56c9b7a3095b2f595de15564d1390f008e52e494c85c19d62efd8807fe61af', '275ecf47f88b35958f2652ce5907de83d3499a0f745345406e775600ee5e9699'), 'tests/windows/webview/TestServer.ps1': ('ec4fa6360d268d22227faf2049e407ca28caacbc4ed12f0dce109a67b687b157', '09ec21e4a26a58ce814b6cb911685d6cb932c614157d588dea35533627112049'), 'tests/windows/app-window-lifetime.ps1': ('389a8f821334b9e852000690f16c15404109a1112f1b8bb65558a28c87673f40', '8721685018a41a54d875262dc534113bb86c1611e902bbba1048a05996be1a18'), 'tests/dex-services/gesher/services/IdentitySecurityTest.java': ('1ad149274d35d02c515b0e6edaf9e56ca8cdff323ba44f5a375c235954c446e2', '10aab95e71618235f830527739f8d7d485114ff29f6361248106a32bf359ea4e'), 'tests/dex-services/gesher/services/AccountClientRemovalProbe.java': ('b23465a06ce6f4c31d086f1a7c535f6e94300fed46c9547e1569c191c35cd56c', 'a58aab5e62fb25b34cd77cde9cf265212e04f92e0fcc9bf2e4730e520b15abad'), 'tests/dex-services/gesher/services/FixtureProtectedOperator.java': (None, '9bb4f44fcfd68c5f6c4bcbc1830d39f87625d2389092d25bafcd3a5477730e41'), 'tests/native/private_data_migration_test.cc': ('900c5bdf46710d18dad003578ea6ee14547db284ae9a6cc6515fada9089e2756', '237265868097ab1f4a2a72716d5c44d9d32afc4d788752c0a9cecfadb04b5a5e'), 'compat/shell/gesher_app.cc': ('88cb15200a0888cafd39c1aab086cb10da69b37ef9df8c39e2f59ef56af9a7ad', '711e419cc3a90fcfc807e9bd545746f129377d75db70005caa0999c6a7948243'), 'compat/shell/private_device_launcher.cc': ('03636aa866802382b7603a2a39070f4ff7ff8196ea8177f1f3226ca4bad1a83a', '963e7df23fd4a29084d284f965ed72596a97d4b7063a87fc49158ea9322d5514'), 'patches/art/0813-explicit-checks-native-stack-reserve.patch': (None, '58c1099a906b4120971a769e41f474ae375d2a16632c7ecf76a58eda253a325e'), 'compat/posix/include/limits.h': ('ad1000a6aa83f302257851a0549af40080ccd1506c65cd4fa626075900bf0a91', 'f942f37f495c109c742e0c2df9e705b3d585246d885c9f276b9a820c5b672799')}
# This diagnostic intentionally retains the old Java provider/server. It can
# qualify native archive progress only, never the current Java or whole runtime.
RETAINED_JAVA = {'app/java/com/gesher/app/AndroidKeyStore.java': ('9ec9d74e7a371168ee08dff23231fa764f17c6ea7d6e16e7fa6e9d8157916abe', '18fda996d1fcd0e96a26ea142e0e7cb53820a11ddd2d9363e83d543320988653'), 'app/java/com/gesher/server/AccountSecretStore.java': ('4eb46b41f10ed5a24c0996dd2175bb42d07a2412d7a49e02b7c7d8b0bd38fc1f', 'b7c092b1414c6822c7ad0430441bec94f769e738b50a2565a90affcef56e7337'), 'app/java/com/gesher/server/SystemServer.java': ('61f856e87e9cc17f7a387b91f94aee98f7a7d4630e7751d7ad50b6b6052a1eee', '3b0b74854efd60db8122c334ed082bce59d692cd2cf870776b118ddf42a4921d'), 'app/java/com/gesher/server/Installer.java': ('6d56c9b7a3095b2f595de15564d1390f008e52e494c85c19d62efd8807fe61af', '275ecf47f88b35958f2652ce5907de83d3499a0f745345406e775600ee5e9699')}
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
    require(job['id'] == 144262632547, 'Wrong actual successful fresh native producer')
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
