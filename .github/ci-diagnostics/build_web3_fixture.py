"""Fork-only fixture compiler: fresh Java APK, authenticated retained class inputs.

No original runtime or application JAR is rebuilt or relabelled by this job.
The produced APK still needs the accepted real native assets added by its consumer.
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
from web3_baseline import historical, select, committed, git, require, sha, RETAINED

SOURCE = 'd0f24b23729d49cb26eb8e13fafd23dffd369d58'
FIXTURE = ROOT / 'fixture-source'
OLD = ROOT / 'producer-source'
APP = 'tests/apps/web3app'
SCRIPT = APP + '/build.sh'
POLICY = ('tools/ci/artifact_receipt.py', 'tools/ci/artifact_candidates.py',
          'tools/ci/github_read.py', 'tools/ci/github_jobs.py', 'tools/ci/receipt_identity.py',
          'tools/surface/download-verified-artifact.py')


def inventory(tree, revision, prefix):
    names = git(tree, 'ls-tree', '-r', '--name-only', revision, '--', prefix).decode().splitlines()
    require(names and SCRIPT in names, 'Missing tracked fixture compiler closure')
    result = {}
    for name in names:
        path = tree / name
        require(path.is_file() and not path.is_symlink(), 'Missing or linked source ' + name)
        result[name] = hashlib.sha256(committed(tree, revision, name)).hexdigest()
    return result


def check_sources(consumer):
    require(len(SOURCE) == 40 and all(letter in '0123456789abcdef' for letter in SOURCE),
            'Fixture source must be explicitly pinned before dispatch')
    for tree, revision in ((OLD, RETAINED), (FIXTURE, SOURCE)):
        require(git(tree, 'rev-parse', 'HEAD').decode().strip() == revision and
                not git(tree, 'status', '--porcelain', '--untracked-files=no'),
                'Wrong or modified secondary checkout')
    policy = {}
    for name in POLICY:
        raw = committed(OLD, RETAINED, name)
        require(raw == committed(ROOT, consumer['checkout'], name), 'Acceptance policy changed: ' + name)
        policy[name] = hashlib.sha256(raw).hexdigest()
    require(committed(FIXTURE, SOURCE, SCRIPT) == committed(OLD, RETAINED, SCRIPT),
            'Focused producer must use the unchanged real fixture build recipe')
    return dict(policy_sha256=policy, fixture_files=inventory(FIXTURE, SOURCE, APP))


def compiler(name):
    executable = Path(shutil.which(name)).resolve()
    version = subprocess.run([str(executable), '-version'], text=True, capture_output=True, check=True)
    return dict(path=str(executable), sha256=sha(executable),
                version=(version.stdout + version.stderr).strip())


def file_record(path):
    require(path.is_file() and not path.is_symlink(), 'Missing regular compiler input/output: ' + str(path))
    return dict(path=str(path.relative_to(ROOT)), size=path.stat().st_size, sha256=sha(path))


def main():
    require(os.environ.get('GITHUB_ACTIONS') == 'true' and
            os.environ.get('GITHUB_REPOSITORY') == 'palmoni5/gesher' and
            os.environ.get('GITHUB_REPOSITORY_ID') == '1478198422' and
            os.environ.get('GITHUB_EVENT_NAME') == 'workflow_dispatch' and
            os.environ.get('GITHUB_REF') == 'refs/heads/codex/ci-pr644-web3-baseline' and
            os.environ.get('GITHUB_WORKFLOW') == 'pr644-web3-baseline' and
            os.environ.get('GITHUB_JOB') == 'build-fixture' and Path.cwd().resolve() == ROOT,
            'Wrong explicit fixture-producer context')
    consumer = receipts.context()
    receipts.check_run(consumer)
    require(not git(ROOT, 'status', '--porcelain', '--untracked-files=no'), 'Modified component checkout')
    proof = check_sources(consumer)
    retained = historical(2)
    specs = [dict(name='framework-classes', producer='framework / framework'),
             dict(name='framework', producer='framework / framework')]
    chosen = select(retained, specs)
    suppliers = {}
    for name, pair in chosen.items():
        require(pair[0]['id'] == 143965687671, 'Unexpected retained framework producer')
        receipts.download(pair[1], ROOT / 'fixture-inputs' / name)
        receipts.receipt(retained, pair[1], pair[0])
        suppliers[name] = receipts.supplier_identity(pair)
    again = select(historical(2), specs)
    require(all(suppliers[name] == receipts.supplier_identity(again[name]) for name in chosen),
            'Retained inputs changed during acquisition')
    classes = ROOT / 'fixture-inputs/framework-classes/framework-classes.zip'
    core = ROOT / 'fixture-inputs/framework-classes/coremod.zip'
    resource = ROOT / 'fixture-inputs/framework/framework-res.apk'
    require({path.name for path in classes.parent.iterdir()} == {'framework-classes.zip', 'coremod.zip'},
            'Unexpected retained class-archive layout')
    # Keep both original ZIPs intact, including case-distinct class names.
    # javac recognizes a module-path archive by the .jar suffix.
    core_jar = ROOT / 'fixture-inputs/coremod.jar'
    shutil.copyfile(core, core_jar)
    require(sha(core) == sha(core_jar), 'Core module copy changed bytes')
    inputs = {name: file_record(path) for name, path in
              (('framework_classes_zip', classes), ('coremod_zip', core),
               ('coremod_jar_same_bytes', core_jar), ('framework_res', resource))}
    tools = {name: compiler(name) for name in ('java', 'javac')}
    output = ROOT / 'fixture-output'
    require(not output.exists(), 'Fresh fixture output already exists')
    command = ['bash', str(FIXTURE / SCRIPT), str(output), '--framework-res', str(resource),
               '--framework-classes', str(classes), '--core-classes', str(core_jar)]
    # The existing script fetches its public version-pinned build tools/R8 and
    # SHA-pinned AndroidX AARs. No substitute compiler recipe is introduced here.
    with (ROOT / 'web3-fixture-build.log').open('w', encoding='utf-8') as log:
        build = subprocess.run(command, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT)
    print((ROOT / 'web3-fixture-build.log').read_text(), end='', flush=True)
    require(build.returncode == 0, 'Actual Web3 fixture compiler failed')
    require({path.name for path in output.iterdir()} == {'web3app.apk'}, 'Unexpected fixture build output')
    require(check_sources(consumer) == proof, 'Fixture source changed during compilation')
    for row in inputs.values():
        require(file_record(ROOT / row['path']) == row, 'Retained compiler input changed')
    again = select(historical(2), specs)
    require(all(suppliers[name] == receipts.supplier_identity(again[name]) for name in chosen),
            'Retained supplier metadata changed during compilation')
    receipts.check_run(consumer)
    receipts.check_checkout(consumer)
    role = dict(schema=1, role='fresh-web3-fixture-apk', context=consumer,
                fixture_source=SOURCE, retained_context=retained, retained_suppliers=suppliers,
                source_proof=proof, compiler=tools, inputs=inputs, command=command,
                output=file_record(output / 'web3app.apk'), build_log_sha256=sha(ROOT / 'web3-fixture-build.log'),
                scope='Focused fixture Java/APK build only; original runtime/JARs retained; native assets and actual Web3 operation require consumer validation')
    (output / 'web3-fixture-role.json').write_text(json.dumps(role, indent=2, sort_keys=True) + '\n')
    print('WEB3_FRESH_FIXTURE ' + json.dumps(role, sort_keys=True), flush=True)


if __name__ == '__main__':
    main()
