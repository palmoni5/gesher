"""Fork-only original14 Web3 component: retained runtime, fresh fixture APK.
Fresh fixture Java, packaged native assets and read-only token diagnostics are
separate from the unchanged historical runtime and its original supplier ledger.
No runtime overlay, query hook or native-network opt-in is used.
"""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/ci'))
import artifact_receipt as receipts
RETAINED = 'a719ab1241f9032a1fa8da22759923b07c948911'
SOURCE = 'd0f24b23729d49cb26eb8e13fafd23dffd369d58'
RUN = '47016710811'
OLD_TREE = ROOT / 'producer-source'
NEW_TREE = ROOT / 'diagnostic-source'
TRACK = 'tests/windows/tracks/54-web3.ps1'
MANIFEST = 'tools/ci/web3_query_artifacts.json'
POLICY = (MANIFEST, 'tools/ci/artifact_receipt.py', 'tools/ci/artifact_candidates.py',
 'tools/ci/github_read.py', 'tools/ci/github_jobs.py', 'tools/ci/receipt_identity.py',
 'tools/surface/download-verified-artifact.py', 'tools/surface/assemble-artifacts.py')
ATTEMPTS = {'windows-x64':1, 'native-libs':1, 'graphics':1, 'angle':1, 'arm64':1,
 'framework':2, 'boot-image':2, 'media':2, 'exec':2, 'webview':2}
PRODUCER = dict(repo='palmoni5/gesher', repo_id='1478198422', head_repo='1478198422',
 run_id=RUN, attempt='1', head=RETAINED, checkout=RETAINED, workflow='ci')
SCOPE = 'Original14 Web3 component only: fresh pinned fixture Java/APK plus native-assets packaging and read-only token diagnostics on retained complete runtime; no latest runtime/installed/native-network feature qualification'
FIXTURE_FILES = {
 'tests/apps/web3app/java/com/gesher/web3app/BindingActivity.java': '1c943ba5635c3f578897a91cb93d12eb05d760f8eea72ae5558176c6b9031329',
 'tests/apps/web3app/java/com/gesher/web3app/NetActivity.java': '2fac9323b6dd6bb1ef242d5ea07147575a2b303829898ab3e273d724072b3c9e',
 TRACK: '7d9334ddb7ac2a3a86a58e4708408d052513ec7f02848e8a5af967fcc1c3d082',
 'tests/windows/web3/NativeNetworkEvidence.ps1': '2df7f8c28315856db418984b24fffdfada6f44d409b7edf3e90ad07f17a8988f',
 'tests/windows/web3/package_native_assets.py': 'e39801818812435f3021ac1e106f56aa016223ab84ada172b43f43a4cdc2a090',
 'tests/windows/web3/test_package_native_assets.py': '5827f23aa9da08674c08226ec44e7be3de5556f15dcbeec6e3becd0cfe1cae1c',
}
CURRENT_WINDOWS = (TRACK, 'tests/windows/web3/NativeNetworkEvidence.ps1',
                   'tests/windows/web3/package_native_assets.py')
def require(value,message):
    if not value: raise RuntimeError(message)
def git(tree,*args):
    return subprocess.check_output(['git',*args],cwd=tree)
def committed(tree,revision,path):
    raw=git(tree,'show',f'{revision}:{path}').replace(b'\r\n',b'\n')
    require((tree/path).read_bytes().replace(b'\r\n',b'\n')==raw,'Modified checked-out source: '+path)
    return raw
def sha(file):
    digest=hashlib.sha256()
    with file.open('rb') as stream:
        while part:=stream.read(1024*1024): digest.update(part)
    return digest.hexdigest()

def historical(attempt):
    context = dict(repo='palmoni5/gesher', repo_id='1478198422', head_repo='1478198422',
                   run_id=RUN, attempt=str(attempt), head=RETAINED, checkout=RETAINED, workflow='ci')
    run = receipts.get_json(f'repos/{context["repo"]}/actions/runs/{RUN}/attempts/{attempt}')
    require(receipts.exact_run(run, RUN, str(attempt), RETAINED, context['repo_id'], context['head_repo'], context['repo'])
            and run['path'] == '.github/workflows/ci.yml' and run['event'] == 'workflow_dispatch',
            'Historical producer execution identity mismatch')
    # A later attempt may rerun an unrelated test. Preserve each actual older
    # execution; never pretend that its producer ran again in the newest attempt.
    latest = receipts.get_json(f'repos/{context["repo"]}/actions/runs/{RUN}')
    require(int(latest['run_attempt']) >= 2 and receipts.exact_run(latest, RUN, str(latest['run_attempt']),
            RETAINED, context['repo_id'], context['head_repo'], context['repo'])
            and latest['path'] == run['path'] and latest['event'] == run['event'], 'Retained run/source changed')
    return context

def select(context, specs):
    jobs = receipts.read_jobs(context)
    inventory = receipts.read_artifacts(f'repos/{context["repo"]}/actions/runs/{context["run_id"]}/artifacts')
    selected = {}
    for spec in specs:
        job = receipts.select_producer(context, jobs, spec['producer'])
        uploads = [step for step in job.get('steps', []) if 'upload' in step.get('name', '').lower()]
        # Other conditional artifact uploads may legitimately be skipped. The
        # unchanged selector below still binds this artifact to the exact
        # successful producer's source, original attempt and upload window.
        require(any(step.get('conclusion') == 'success' for step in uploads),
                'Producer lacks its real successful upload execution')
        if spec['name'] == 'windows-x64':
            require(job['id'] == 143948041100, 'Wrong actual native producer')
        elif spec['name'] == 'framework':
            require(job['id'] == 143965687671, 'Wrong actual framework producer')
        item = receipts.select_supplier(context, inventory, spec['name'], job, total_count_max=500)
        selected[spec['name']] = (job, item)
    return selected

def verify_old_vm(directory, original):
    # The ordinary host-role CLI intentionally accepts only its current run.
    # Here the sealed bundle has already authenticated an explicitly older run.
    # Prove that assembly retained every byte of that native supplier, then use
    # the unchanged portable selected-link verifier with its ORIGINAL context.
    # No current-run identity or GITHUB_* variable is substituted.
    import importlib.util
    require(original.is_dir() and not original.is_symlink(), 'Missing older native supplier directory')
    for file in original.rglob('*'):
        require(not file.is_symlink(), 'Linked older native supplier member')
        if file.is_dir():
            continue
        target = directory / file.relative_to(original)
        require(file.is_file() and not file.is_symlink() and target.is_file()
                and not target.is_symlink() and sha(file) == sha(target),
                f'Older native supplier changed during assembly: {file.relative_to(original)}')
    expected = dict(source=PRODUCER['checkout'], repository=PRODUCER['repo'],
                    repository_id=PRODUCER['repo_id'], run=PRODUCER['run_id'],
                    attempt=PRODUCER['attempt'], event='workflow_dispatch',
                    supplier_head=PRODUCER['head'], head_repository_id=PRODUCER['head_repo'])
    role = json.loads((directory / 'web3-production-role.json').read_text(encoding='utf-8'))
    require(all(role.get(key) == value for key, value in expected.items()),
            'Older VM role differs from its explicit authenticated producer')
    require(role.get('role') == 'production' and role.get('test_hook_compiled') is False
            and role.get('executable') == 'dalvikvm.exe', 'Not the older default production VM')
    require(sha(directory / 'dalvikvm.exe') == role['executable_sha256']
            and sha(directory / 'dalvikvm.map') == role['executable_map_sha256'],
            'Older VM executable/map differs from its sealed role')
    spec = importlib.util.spec_from_file_location('ui_old_vm_roles', OLD_TREE / 'tools/web3/host_roles.py')
    roles = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(roles)
    require(roles.SENTINEL not in (directory / 'dalvikvm.exe').read_bytes()
            and not (directory / roles.HOOK).exists(), 'Query hook present in ordinary UI runtime')
    roles.installer_excludes_fixture()
    links = role.get('selected_link')
    if links is not None:
        require(isinstance(links, dict) and 'dalvikvm.exe' in links, 'Missing older VM selected link')
        links = {'dalvikvm.exe': links['dalvikvm.exe']}
    roles.verify_selected(directory, links, role['compiler'], expected, {'dalvikvm.exe'}, 'production')
    print('WEB3_BASELINE_OLDER_VM ' + json.dumps(dict(scope=SCOPE, producer=expected,
          executable_sha256=role['executable_sha256'], map_sha256=role['executable_map_sha256']), sort_keys=True))
    return dict(context=expected, executable_sha256=role['executable_sha256'],
                map_sha256=role['executable_map_sha256'], test_hook_compiled=False)


def source_proof(consumer):
    for tree,revision in ((OLD_TREE,RETAINED),(NEW_TREE,SOURCE)):
        require(git(tree,'rev-parse','HEAD').decode().strip()==revision and
                not git(tree,'status','--porcelain','--untracked-files=no'),'Wrong/modified secondary source')
    # These are runtime Java/framework/boot inputs, not the separately rebuilt
    # test APK. Native authority diagnostics are intentionally NOT qualified here.
    unchanged = ('app', 'assets', 'patches', 'tools/boot-image',
        'cmake/aosp/framework.cmake', 'tests/windows/webview', 'tests/windows/helpers',
        'tests/windows/run-web3-query-component.ps1', 'tools/package/gesher-control-panel.ps1')
    require(not git(ROOT,'diff','--name-only',RETAINED,SOURCE,'--',*unchanged),
        'Retained runtime Java/framework/boot or original fixture dependency changed')
    changed = set(git(ROOT,'diff','--name-only',RETAINED,SOURCE,'--',
        'tests/apps/web3app','tests/windows/web3',TRACK).decode().splitlines())
    require(changed == set(FIXTURE_FILES), 'Unexpected fixture source changes')
    for path, expected in FIXTURE_FILES.items():
        require(hashlib.sha256(committed(NEW_TREE,SOURCE,path)).hexdigest() == expected,
                'Reviewed fixture source bytes changed: '+path)
    # Full reviewed track bytes pin all original14 criteria/deadlines/consent
    # checks, plus only the declared packaging and diagnostic changes. No old
    # two-block-only assertion is applicable to this deliberately fresh fixture.
    fixture_files = {}
    for path in git(NEW_TREE,'ls-tree','-r','--name-only',SOURCE,'--','tests/apps/web3app').decode().splitlines():
        file = NEW_TREE/path
        require(file.is_file() and not file.is_symlink(), 'Linked/missing current fixture source: '+path)
        fixture_files[path] = hashlib.sha256(committed(NEW_TREE,SOURCE,path)).hexdigest()
    policy={}
    for path in POLICY:
        raw=committed(OLD_TREE,RETAINED,path)
        require(raw==committed(ROOT,consumer['checkout'],path),'Acceptance policy changed: '+path)
        policy[path]=hashlib.sha256(raw).hexdigest()
    return dict(retained_source=RETAINED,fixture_source=SOURCE,unchanged_runtime_inputs=unchanged,
        declared_fixture_changes=FIXTURE_FILES,fixture_files=fixture_files,policy_sha256=policy,
        old_track_sha256=hashlib.sha256(committed(OLD_TREE,RETAINED,TRACK)).hexdigest(),
        track_sha256=FIXTURE_FILES[TRACK])

def receive_fresh_fixture(consumer, proof):
    specs = [dict(name='web3-native-fixture-apk', producer='build-fixture')]
    selected = select(consumer,specs)['web3-native-fixture-apk']
    destination = ROOT/'fresh-fixture'
    require(not destination.exists(), 'Fresh fixture destination already exists')
    receipts.download(selected[1],destination)
    again = select(consumer,specs)['web3-native-fixture-apk']
    require(receipts.supplier_identity(selected) == receipts.supplier_identity(again),
            'Fresh current-run fixture supplier changed during download')
    receipts.check_run(consumer)
    receipts.receipt(consumer,selected[1],selected[0])
    require({path.name for path in destination.iterdir()} == {'web3app.apk','web3-fixture-role.json'} and
            all(path.is_file() and not path.is_symlink() for path in destination.iterdir()),
            'Unexpected fresh fixture artifact layout')
    role = json.loads((destination/'web3-fixture-role.json').read_text(encoding='utf-8'))
    require(role.get('schema') == 1 and role.get('role') == 'fresh-web3-fixture-apk' and
            role.get('context') == consumer and role.get('fixture_source') == SOURCE,
            'Fresh fixture source/current-run identity mismatch')
    require(role.get('retained_context') == historical(2), 'Wrong retained compiler context')
    compiler_specs = [dict(name=name,producer='framework / framework')
                      for name in ('framework-classes','framework')]
    compiler_suppliers = select(role['retained_context'],compiler_specs)
    require(all(pair[0]['id'] == 143965687671 for pair in compiler_suppliers.values()) and
            role.get('retained_suppliers') == {name:list(receipts.supplier_identity(pair))
                                               for name,pair in compiler_suppliers.items()},
            'Fresh fixture retained compiler supplier mismatch')
    # The producer uses the same six acceptance modules plus the same complete
    # pinned Java/resources/assets recipe closure; do not infer these from its label.
    producer_policy = {name:proof['policy_sha256'][name] for name in POLICY
                       if name not in (MANIFEST,'tools/surface/assemble-artifacts.py')}
    require(role.get('source_proof') == dict(policy_sha256=producer_policy,
            fixture_files=proof['fixture_files']), 'Fresh fixture compiler source proof mismatch')
    apk = destination/'web3app.apk'
    expected_output = dict(path='fixture-output/web3app.apk',size=apk.stat().st_size,sha256=sha(apk))
    require(role.get('output') == expected_output, 'Fresh APK differs from producer byte proof')
    return dict(supplier=receipts.supplier_identity(selected),role=role,
        downloaded_apk=dict(path=str(apk.relative_to(ROOT)),size=apk.stat().st_size,sha256=sha(apk)),
        role_sha256=sha(destination/'web3-fixture-role.json'))

def main():
    require(os.environ.get('GITHUB_ACTIONS')=='true' and os.environ.get('GITHUB_REPOSITORY')=='palmoni5/gesher'
        and os.environ.get('GITHUB_REPOSITORY_ID')=='1478198422' and os.environ.get('GITHUB_EVENT_NAME')=='workflow_dispatch'
        and os.environ.get('GITHUB_REF')=='refs/heads/codex/ci-pr644-web3-baseline'
        and os.environ.get('GITHUB_WORKFLOW')=='pr644-web3-baseline' and os.environ.get('GITHUB_JOB')=='baseline',
        'Wrong explicit baseline context')
    require(Path.cwd().resolve()==ROOT and os.environ.get('GESHER_COHOST_NATIVE_NETWORK') in (None,'','0'),
        'Wrong checkout or native-network opt-in present')
    consumer=receipts.context()
    receipts.check_run(consumer)
    require(not git(ROOT,'status','--porcelain','--untracked-files=no'),'Modified consumer sources')
    proof=source_proof(consumer)
    fresh_fixture=receive_fresh_fixture(consumer,proof)
    specs=[s for s in receipts.batch_manifest(committed(OLD_TREE,RETAINED,MANIFEST)) if s['name']!='web3-query-hook']
    require({s['name'] for s in specs}==set(ATTEMPTS),'Unexpected ordinary supplier roles')
    suppliers,contexts={},{}
    for attempt in (1,2):
        context=historical(attempt)
        subset=[s for s in specs if ATTEMPTS[s['name']]==attempt]
        selected=select(context,subset)
        for spec in subset:
            receipts.download(selected[spec['name']][1],ROOT/'retained-suppliers'/spec['destination'])
        again=select(historical(attempt),subset)
        for name,pair in selected.items():
            require(receipts.supplier_identity(pair)==receipts.supplier_identity(again[name]),'Supplier changed during download')
            suppliers[name],contexts[name]=receipts.supplier_identity(pair),context
            receipts.receipt(context,pair[1],pair[0])
    for spec in specs:
        subprocess.run([sys.executable,'tools/surface/assemble-artifacts.py','--source',
            str(ROOT/'retained-suppliers'/spec['destination']),'--destination','dist',
            '--ledger','retained-owners.json','--owner',spec['destination']],check=True)
    native_role=verify_old_vm(ROOT/'dist',ROOT/'retained-suppliers/windows_x64')
    retained_apk=ROOT/'dist/web3app.apk'
    require(retained_apk.is_file() and not retained_apk.is_symlink(), 'Missing original retained APK')
    retained_apk_record=dict(path='dist/web3app.apk',size=retained_apk.stat().st_size,sha256=sha(retained_apk))
    retained_ledger_sha256=sha(ROOT/'retained-owners.json')
    retained_native_inputs={}
    for name in ('web3_network.so','web3_network_arm64.so'):
        path=ROOT/'dist'/name
        require(path.is_file() and not path.is_symlink(),'Missing original native fixture input: '+name)
        retained_native_inputs[name]=dict(path='dist/'+name,size=path.stat().st_size,sha256=sha(path))
    fixture=ROOT/'baseline-fixture'
    # Copy only tracked, unchanged old fixture files; do not follow a link or
    # import an incidental untracked file from the secondary checkout.
    for path in git(OLD_TREE,'ls-tree','-r','--name-only',RETAINED,'--','tests/windows').decode().splitlines():
        source=OLD_TREE/path
        require(source.is_file() and not source.is_symlink(),'Linked/missing old fixture file: '+path)
        target=fixture/path
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(source,target)
    for path in CURRENT_WINDOWS:
        source=NEW_TREE/path
        require(source.is_file() and not source.is_symlink(),'Linked/missing current fixture file: '+path)
        target=fixture/path
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes(committed(NEW_TREE,SOURCE,path))
    panel=fixture/'tools/package/gesher-control-panel.ps1'
    panel.parent.mkdir(parents=True)
    panel.write_bytes(committed(OLD_TREE,RETAINED,'tools/package/gesher-control-panel.ps1'))
    original=committed(OLD_TREE,RETAINED,'tests/windows/run-web3-query-component.ps1')
    setup=original[:original.index(b'# A separate negative control explicitly executes')]
    parameter=b"param([Parameter(Mandatory)][string] $Dir, [string] $RuntimeExe = '')"
    require(setup.count(parameter)==1,'Original runner parameter boundary changed')
    setup=setup.replace(parameter,parameter[:-1]+b', [Parameter(Mandatory)][string] $FixtureApk)',1)
    start=original.index(b'# Execute the original14 real Web3 cases')
    end=original.index(b'$originalFailed = $failed',start)
    cases=original[start:end]
    invocation=b'. "$PSScriptRoot/tracks/54-web3.ps1" -Web3RuntimeExe $RuntimeExe'
    require(cases.count(invocation)==1,'Original14 track invocation changed')
    cases=cases.replace(invocation,invocation+b' -Web3FixtureApk $FixtureApk',1)
    integrity=r'''
# Component evidence after the unchanged original14 teardown; no acceptance
# timer or consent changes. Inputs retain their distinct historical/current roles.
$component = Get-Content -LiteralPath 'web3-baseline-context.json' -Raw | ConvertFrom-Json
function Require-Web3Bytes([string] $Path, $Expected) {
  $item = Get-Item -LiteralPath $Path -ErrorAction Stop
  $actual = (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant()
  if ($item.Length -ne $Expected.size -or $actual -ne $Expected.sha256) {
    throw "Web3 component input/output bytes changed: $Path"
  }
  return @{ path = $item.FullName; size = $item.Length; sha256 = $actual }
}
$oldApk = Require-Web3Bytes (Join-Path $Dir 'web3app.apk') $component.retained_apk
$freshApk = Require-Web3Bytes $FixtureApk $component.fresh_fixture.downloaded_apk
if ((Get-FileHash -LiteralPath 'retained-owners.json' -Algorithm SHA256).Hash.ToLowerInvariant() -ne $component.retained_ledger_sha256) {
  throw 'Original retained runtime owner ledger changed'
}
$derivedRecords = @(Get-ChildItem -Path (Join-Path $root 'web3-native-fixture-*/native-assets.json') -File)
if ($derivedRecords.Count -ne 1) { throw 'Missing or ambiguous derived native fixture evidence' }
$derived = Get-Content -LiteralPath $derivedRecords[0].FullName -Raw | ConvertFrom-Json
if ($derived.kind -ne 'derived-web3-native-fixture' -or $derived.publication -ne 'published' -or
    $derived.inputs.Count -ne 3 -or $derived.inputs[0].sha256 -ne $freshApk.sha256) {
  throw 'Derived APK does not identify the separately accepted fresh fixture input'
}
$x86 = Require-Web3Bytes (Join-Path $Dir 'web3_network.so') $component.retained_native_inputs.'web3_network.so'
$arm64 = Require-Web3Bytes (Join-Path $Dir 'web3_network_arm64.so') $component.retained_native_inputs.'web3_network_arm64.so'
if ($derived.inputs[1].sha256 -ne $x86.sha256 -or $derived.inputs[2].sha256 -ne $arm64.sha256) {
  throw 'Derived native assets differ from accepted retained native inputs'
}
$derivedApk = Require-Web3Bytes $derived.output.path $derived.output
@{ scope = $component.scope; original14_failures = $failed; retained_apk = $oldApk;
   retained_ledger_sha256 = $component.retained_ledger_sha256; fresh_apk = $freshApk;
   derived_apk = $derivedApk; native_assets_record = $derivedRecords[0].FullName;
   native_assets_record_sha256 = (Get-FileHash -LiteralPath $derivedRecords[0].FullName -Algorithm SHA256).Hash.ToLowerInvariant()
} | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath 'web3-baseline-runtime-evidence.json' -Encoding utf8
Write-Host "WEB3_BASELINE original14 failures=$failed; fresh fixture APK on ordinary retained runtime, native-network option OFF; component-only"
if ($failed) { exit 1 }
'''.encode()
    runner=setup+cases+integrity
    (fixture/'tests/windows/run-original14.ps1').write_bytes(runner)
    require(source_proof(consumer)==proof,'Pinned source proof changed during preparation')
    again=select(consumer,[dict(name='web3-native-fixture-apk',producer='build-fixture')])['web3-native-fixture-apk']
    require(list(receipts.supplier_identity(again))==list(fresh_fixture['supplier']),
            'Fresh fixture metadata changed before execution')
    require(sha(ROOT/'fresh-fixture/web3app.apk')==fresh_fixture['downloaded_apk']['sha256'] and
            sha(retained_apk)==retained_apk_record['sha256'] and
            sha(ROOT/'retained-owners.json')==retained_ledger_sha256,
            'Component input bytes changed before execution')
    receipts.check_run(consumer)
    receipts.check_checkout(consumer)
    evidence=dict(scope=SCOPE,consumer=consumer,source_proof=proof,retained_contexts=contexts,
        retained_suppliers=suppliers,ordinary_native_role=native_role,
        retained_apk=retained_apk_record,retained_ledger_sha256=retained_ledger_sha256,
        retained_native_inputs=retained_native_inputs,
        fresh_fixture=fresh_fixture,
        original14_setup_sha256=hashlib.sha256(setup).hexdigest(),
        original14_cases_sha256=hashlib.sha256(cases).hexdigest(),
        original14_runner_sha256=hashlib.sha256(runner).hexdigest(),native_network_option='OFF')
    (ROOT/'web3-baseline-context.json').write_text(json.dumps(evidence,indent=2)+'\n')
    print('WEB3_BASELINE_CONTEXT '+json.dumps(evidence,sort_keys=True),flush=True)

if __name__=='__main__': main()
