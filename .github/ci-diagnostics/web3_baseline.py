"""Fork-only original14 Web3 baseline: original runtime, one fixture-input fix.
No compiler, native overlay, query hook or native-network opt-in is used.
Historical suppliers retain their real original attempt/source identities.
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
SOURCE = '78bc3097cb79b4725e0851d35358bd790bb83ec9'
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
SCOPE = 'Original14 Web3 component baseline only: retained complete runtime plus one fixture-input correction; no latest runtime/installed/native-network feature qualification'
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
    require(not git(ROOT,'diff','--name-only',RETAINED,SOURCE,'--','app','assets/webview-auth-extension',
        'tests/apps/web3app','tests/windows/web3','tests/windows/webview','tests/windows/helpers',
        'tests/windows/run-web3-query-component.ps1','tools/package/gesher-control-panel.ps1'),
        'Web3 app/compiler inputs/original harness dependencies changed')
    policy={}
    for path in POLICY:
        raw=committed(OLD_TREE,RETAINED,path)
        require(raw==committed(ROOT,consumer['checkout'],path),'Acceptance policy changed: '+path)
        policy[path]=hashlib.sha256(raw).hexdigest()
    old,new=committed(OLD_TREE,RETAINED,TRACK),committed(NEW_TREE,SOURCE,TRACK)
    additions=(b"# The persistent fixture device inherits the first launcher's environment.\n"
       b'# Later Web3Run environment changes cannot supply its native fixture path.\n'
       b'$savedWeb3Native = $env:GESHER_WEB3_NATIVE\n'
       b"$env:GESHER_WEB3_NATIVE = NoDrive ([IO.Path]::GetFullPath((Join-Path $Dir 'web3_network.so')))\n",
       b'  if ($null -eq $savedWeb3Native) { Remove-Item Env:GESHER_WEB3_NATIVE -ErrorAction SilentlyContinue }\n'
       b'  else { $env:GESHER_WEB3_NATIVE = $savedWeb3Native }\n')
    stripped=new
    for addition in additions:
        require(stripped.count(addition)==1,'Expected exact preboot fixture environment correction')
        stripped=stripped.replace(addition,b'',1)
    require(stripped==old,'Track differs beyond preboot fixture environment correction')
    return dict(retained_source=RETAINED,fixture_source=SOURCE,unchanged_app_and_dependencies=True,
        policy_sha256=policy,old_track_sha256=hashlib.sha256(old).hexdigest(),track_sha256=hashlib.sha256(new).hexdigest())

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
    fixture=ROOT/'baseline-fixture'
    # Copy only tracked, unchanged old fixture files; do not follow a link or
    # import an incidental untracked file from the secondary checkout.
    for path in git(OLD_TREE,'ls-tree','-r','--name-only',RETAINED,'--','tests/windows').decode().splitlines():
        source=OLD_TREE/path
        require(source.is_file() and not source.is_symlink(),'Linked/missing old fixture file: '+path)
        target=fixture/path
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(source,target)
    (fixture/TRACK).write_bytes(committed(NEW_TREE,SOURCE,TRACK))
    panel=fixture/'tools/package/gesher-control-panel.ps1'
    panel.parent.mkdir(parents=True)
    panel.write_bytes(committed(OLD_TREE,RETAINED,'tools/package/gesher-control-panel.ps1'))
    original=committed(OLD_TREE,RETAINED,'tests/windows/run-web3-query-component.ps1')
    setup=original[:original.index(b'# A separate negative control explicitly executes')]
    start=original.index(b'# Execute the original14 real Web3 cases')
    end=original.index(b'$originalFailed = $failed',start)
    runner=setup+original[start:end]+b'\nWrite-Host "WEB3_BASELINE original14 failures=$failed; ordinary retained runtime, native-network option OFF"\nif ($failed) { exit 1 }\n'
    (fixture/'tests/windows/run-original14.ps1').write_bytes(runner)
    receipts.check_run(consumer)
    receipts.check_checkout(consumer)
    evidence=dict(scope=SCOPE,consumer=consumer,source_proof=proof,retained_contexts=contexts,
        retained_suppliers=suppliers,ordinary_native_role=native_role,
        original14_setup_sha256=hashlib.sha256(setup).hexdigest(),
        original14_runner_sha256=hashlib.sha256(runner).hexdigest(),native_network_option='OFF')
    (ROOT/'web3-baseline-context.json').write_text(json.dumps(evidence,indent=2)+'\n')
    print('WEB3_BASELINE_CONTEXT '+json.dumps(evidence,sort_keys=True),flush=True)

if __name__=='__main__': main()
