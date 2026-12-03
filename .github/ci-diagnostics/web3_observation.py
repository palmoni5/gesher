"""Original Web3 assertions with explicit current native and retained Java producers.

Diagnostic only: no GITHUB identity override, no rewritten acceptance policy and
no claim that this mixed payload qualifies a complete current runtime.
"""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
from installer_component import ROOT, receipts, require, committed, git, UNCHANGED
from native_contract_supplier_context import NATIVE

JAVA = dict(repo='palmoni5/gesher', repo_id='1478198422', head_repo='1478198422',
    run_id='47131001353', attempt='1', head='eaa6d78d36200ee43bdc7248e9289bb4be1acced',
    checkout='eaa6d78d36200ee43bdc7248e9289bb4be1acced', workflow='ci')
consumer = receipts.context()
require(consumer['repo'] == 'palmoni5/gesher'
        and consumer['workflow'] == 'pr644-runtime-startup-diagnostic'
        and os.environ['GITHUB_JOB'] in ('web3-observations', 'windowing-observations', 'codegen-observations'), 'Wrong scoped diagnostic receiver')
receipts.check_run(consumer)
native_source, java_source = ROOT/'native-observation-source', ROOT/'java-observation-source'
for source, context in ((native_source, NATIVE), (java_source, JAVA)):
    require(git(source, 'rev-parse', 'HEAD').decode().strip() == context['checkout']
            and not git(source, 'status', '--porcelain', '--untracked-files=no'), 'Modified producer checkout')
for name in set(UNCHANGED):
    require(committed(native_source, NATIVE['checkout'], name) == committed(java_source, JAVA['checkout'], name)
            == committed(ROOT, consumer['checkout'], name), 'Policy or original driver changed: '+name)
for name in ('tools/ci/web3_query_artifacts.json', 'tools/web3/host_roles.py',
        'tests/windows/run-web3-query-component.ps1', 'tests/windows/tracks/54-web3.ps1'):
    # Execute the two producers' identical current driver, not the historical
    # diagnostic receiver's older track. No assertion is rewritten or removed.
    require(committed(native_source, NATIVE['checkout'], name) == committed(java_source, JAVA['checkout'], name),
            'Actual producer policy or original driver changed: '+name)
def app_tree(source, revision):
    return git(source, 'ls-tree', '-r', revision, '--', 'app').decode().splitlines()
before, after = app_tree(java_source, JAVA['checkout']), app_tree(native_source, NATIVE['checkout'])
changed = {line.split('\t',1)[1] for line in set(before)^set(after)}
require(changed == {'app/java/com/gesher/server/Installer.java'}, 'Unexpected retained Java source delta')
specs = receipts.batch_manifest(committed(native_source, NATIVE['checkout'], 'tools/ci/web3_query_artifacts.json'))
groups = [(NATIVE, [s for s in specs if s['name'] in ('windows-x64','web3-query-hook')]),
          (JAVA, [s for s in specs if s['name'] not in ('windows-x64','web3-query-hook')])]
selected = {}
base = ROOT/'web3-observation-suppliers'
base.mkdir()
for context, group in groups:
    batch = receipts.batch_snapshot(context, group)
    for spec in group:
        receipts.download(batch[spec['name']][1], base/spec['destination'])
    again = receipts.batch_snapshot(context, group, revalidate=True)
    require(all(receipts.supplier_identity(batch[name]) == receipts.supplier_identity(again[name]) for name in batch),
            'Supplier changed during transfer')
    selected.update({name: dict(context=context, identity=receipts.supplier_identity(item)) for name,item in again.items()})
    for name,(job,artifact) in again.items(): receipts.receipt(context, artifact, job)
module = importlib.util.spec_from_file_location('observed_assembler', ROOT/'tools/surface/assemble-artifacts.py')
assembler = importlib.util.module_from_spec(module); module.loader.exec_module(assembler)
for spec in specs: assembler.assemble(base/spec['destination'], ROOT/'dist', ROOT/'web3-observation-owners.json', spec['destination'])
module = importlib.util.spec_from_file_location('observed_host_roles', native_source/'tools/web3/host_roles.py')
roles = importlib.util.module_from_spec(module); module.loader.exec_module(roles)
dist = ROOT/'dist'
info = dict(source=NATIVE['checkout'], repository=NATIVE['repo'], repository_id=NATIVE['repo_id'],
    run=NATIVE['run_id'], attempt=NATIVE['attempt'], event='workflow_dispatch',
    supplier_head=NATIVE['head'], head_repository_id=NATIVE['head_repo'])
production = json.loads((dist/'web3-production-role.json').read_text())
hook = json.loads((dist/'web3-query-hook-role.json').read_text())
for role, expected, file, map_file in ((production, 'production', 'dalvikvm.exe', 'dalvikvm.map'),
        (hook, 'query-hook', roles.HOOK, 'dalvikvm-web3-query-test.map')):
    require(all(role[key] == value for key,value in info.items()) and role['role'] == expected, 'Wrong actual native role')
    require(roles.sha(dist/file) == role['executable_sha256']
            and roles.sha(dist/map_file) == role['executable_map_sha256'], 'Wrong native executable/map bytes')
require(production['test_hook_compiled'] is False and hook['test_hook_compiled'] is True
        and roles.SENTINEL not in (dist/'dalvikvm.exe').read_bytes()
        and roles.SENTINEL in (dist/roles.HOOK).read_bytes(), 'Native role boundary changed')
require(hook['compiler'] == production['compiler'] and hook['shared_sources'] == production['shared_sources'] == roles.sources()
        and hook['production_runtime_sha256'] == production['executable_sha256']
        and set(hook['changed_compile_definitions']) == roles.CHANGED, 'Native compiler/shared source boundary changed')
roles.verify_selected(dist, production.get('selected_link'), production['compiler'], info,
    roles.production_targets(dist, production, info, hook=True), 'production')
roles.verify_selected(dist, hook.get('selected_link'), hook['compiler'], info, {roles.HOOK}, 'query-hook')
driver = committed(java_source, JAVA['checkout'], 'tests/windows/run-web3-query-component.ps1').decode()
old = 'ACTUAL_WEB3_QUERY_COMPONENT source=$env:GITHUB_SHA'
require(driver.count(old) == 1, 'Driver source label changed')
driver = driver.replace(old, 'MIXED_UIA_OBSERVATION native-source='+NATIVE['checkout']+' java-source='+JAVA['checkout']+' consumer-source=$env:GITHUB_SHA')
if os.environ['GITHUB_JOB'] == 'web3-observations':
    (java_source/'tests/windows/run-web3-observation.ps1').write_text(driver, encoding='utf-8')
elif os.environ['GITHUB_JOB'] == 'codegen-observations':
    name = 'tests/windows/run-tests.ps1'
    before = committed(java_source, JAVA['checkout'], name)
    for path in (name, 'tests/windows/tracks/70-codegen.ps1'):
        require(committed(java_source, JAVA['checkout'], path) == committed(native_source, NATIVE['checkout'], path),
                'Original codegen driver differs: '+path)
    require(git(java_source, 'ls-tree', '-r', JAVA['checkout'], '--', 'tests/windows/helpers')
            == git(native_source, 'ls-tree', '-r', NATIVE['checkout'], '--', 'tests/windows/helpers'),
            'Original shard helper definitions differ')
    marker = b'foreach ($shardTrack in $testTracks) {'
    require(before.count(marker) == 1, 'Original shard iteration changed')
    selection = b"$testTracks = @($testTracks | Where-Object Name -ceq '70-codegen.ps1')\nif ($testTracks.Count -ne 1) { throw 'Expected exactly the original complete codegen track' }\n"
    after = before.replace(marker, selection+marker)
    (java_source/'tests/windows/run-codegen-observation.ps1').write_bytes(after)
    (ROOT/'codegen-fixture-observation.json').write_text(json.dumps(dict(
        source=JAVA, native_source=NATIVE, driver_sha256=[hashlib.sha256(raw).hexdigest() for raw in (before,after)],
        track_sha256=hashlib.sha256(committed(java_source,JAVA['checkout'],'tests/windows/tracks/70-codegen.ps1')).hexdigest(),
        scope='Only track selection narrowed to complete original70; every assertion, mode and deadline unchanged; mixed observation'),indent=2)+'\n')
else:
    fixture_revision = '5f3903effcae6ba774086cff65b6b54d3ecd1968'
    fixture_source = ROOT/'windowing-fixture-source'
    expected = git(ROOT, 'rev-parse', fixture_revision).decode().strip()
    require(git(fixture_source, 'rev-parse', 'HEAD').decode().strip() == expected
            and not git(fixture_source, 'status', '--porcelain', '--untracked-files=no'), 'Modified fixture checkout')
    # Preserve the complete original windowing shard and all of its assertions.
    # Only these two reviewed, separately pinned evidence additions are overlaid.
    fixture_deltas = {}
    for name in ('tests/windows/webview/TestServer.ps1', 'tests/windows/app-window-lifetime.ps1'):
        before = committed(java_source, JAVA['checkout'], name)
        require(before == committed(native_source, NATIVE['checkout'], name), 'Producer windowing fixture differs')
        after = committed(fixture_source, expected, name)
        fixture_deltas[name] = [hashlib.sha256(raw).hexdigest() for raw in (before, after)]
        (java_source/name).write_bytes(after)
    mode = os.environ.get('DIAGNOSTIC_AX_MODE', '')
    require(mode in ('', 'basic'), 'Unexpected diagnostic AX configuration')
    if mode:
        name = 'tests/windows/webview/Features.ps1'
        before = committed(java_source, JAVA['checkout'], name)
        require(before == committed(native_source, NATIVE['checkout'], name), 'Producer feature driver differs')
        original = b"$psi.Environment['GESHER_WEBVIEW_ARGS'] = '--use-fake-device-for-media-stream'"
        require(before.count(original) == 1, 'Original browser configuration changed')
        after = before.replace(original, original[:-1] + b" --force-renderer-accessibility=basic'")
        (java_source/name).write_bytes(after)
        fixture_deltas[name] = [hashlib.sha256(raw).hexdigest() for raw in (before, after)]
    (ROOT/'windowing-fixture-observation.json').write_text(json.dumps(dict(
        source=expected, changed=fixture_deltas, diagnostic_ax_mode=mode,
        scope='HTTP/menu evidence and explicit AX browser configuration; original shard/assertions/deadlines unchanged'), indent=2)+'\n')
receipts.check_run(consumer); receipts.check_checkout(consumer)
(ROOT/'web3-observation-context.json').write_text(json.dumps(dict(
    scope='Mixed native/Java observations only; original assertions/deadlines unchanged; not full qualification',
    consumer=consumer, native=NATIVE, retained_java=JAVA, suppliers=selected,
    retained_java_source_delta={name: [hashlib.sha256(committed(source,context['checkout'],name)).hexdigest()
        for source,context in ((java_source,JAVA),(native_source,NATIVE))] for name in changed},
    driver_change=('Only the final source label discloses the two actual producers' if os.environ['GITHUB_JOB'] == 'web3-observations'
        else 'Complete original70 only, selection disclosed in codegen-fixture-observation.json' if os.environ['GITHUB_JOB'] == 'codegen-observations'
        else 'Original windowing driver; two diagnostic fixture overlays disclosed in windowing-fixture-observation.json')), indent=2)+'\n')
