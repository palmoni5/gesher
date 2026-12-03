"""Fork-only host JDK/DPAPI component; retained compiler classes are not new ART."""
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

SOURCE = 'a792da63729a664a8ff4b99e05157bad506cd007'
PRODUCER = dict(repo='palmoni5/gesher', repo_id='1478198422', head_repo='1478198422',
    run_id='47077087622', attempt='1', workflow='ci',
    head='68b6c2d07f5ffe7e73db1d5c2aaf3201cdb9ce83', checkout='68b6c2d07f5ffe7e73db1d5c2aaf3201cdb9ce83')
POLICY = ('tools/ci/package_artifacts.json', 'tools/ci/artifact_receipt.py', 'tools/ci/artifact_candidates.py',
    'tools/ci/github_read.py', 'tools/ci/github_jobs.py', 'tools/ci/receipt_identity.py',
    'tools/surface/download-verified-artifact.py', 'tools/surface/assemble-artifacts.py')


def require(value, why):
    if not value:
        raise RuntimeError(why)


def git(root, *args):
    return subprocess.check_output(['git', *args], cwd=root)


def blob(root, revision, path):
    raw = git(root, 'show', revision + ':' + path)
    require((root / path).read_bytes().replace(b'\r\n', b'\n') == raw.replace(b'\r\n', b'\n'), 'Modified source: ' + path)
    return raw


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def select():
    receipts.check_run(PRODUCER)
    run = receipts.get_json(f'repos/{PRODUCER["repo"]}/actions/runs/{PRODUCER["run_id"]}/attempts/1')
    require(receipts.exact_run(run, PRODUCER['run_id'], '1', PRODUCER['head'], PRODUCER['repo_id'],
        PRODUCER['head_repo'], PRODUCER['repo']) and run['path'] == '.github/workflows/ci.yml'
        and run['event'] == 'workflow_dispatch', 'Wrong retained compiler execution')
    job = receipts.select_producer(PRODUCER, receipts.read_jobs(PRODUCER), 'framework / framework')
    require(job['id'] == 144153317223, 'Wrong original successful compiler producer')
    items = receipts.read_artifacts(f'repos/{PRODUCER["repo"]}/actions/runs/{PRODUCER["run_id"]}/artifacts', name='framework-classes')
    item = receipts.select_supplier(PRODUCER, items, 'framework-classes', job)
    require(item['id'] == 15706602200 and item['digest'] ==
        'sha256:abb6008aba411c9a52a675e7a7a80c38d951a33bff7b95f6ab2faa156f8b281b', 'Retained compiler bytes changed')
    return job, item


def main():
    require(os.name == 'nt' and os.environ.get('GITHUB_ACTIONS') == 'true'
        and os.environ.get('GITHUB_REPOSITORY') == 'palmoni5/gesher'
        and os.environ.get('GITHUB_REPOSITORY_ID') == '1478198422'
        and os.environ.get('GITHUB_EVENT_NAME') == 'workflow_dispatch'
        and os.environ.get('GITHUB_REF') == 'refs/heads/codex/ci-pr644-keystore-race'
        and os.environ.get('GITHUB_WORKFLOW') == 'pr644-keystore-dpapi-component'
        and os.environ.get('GITHUB_JOB') == 'keystore-protection', 'Wrong fork-only host component context')
    consumer = receipts.context()
    receipts.check_run(consumer)
    source, producer = ROOT / 'keystore-source', ROOT / 'framework-producer-source'
    for checkout, revision in ((ROOT, consumer['checkout']), (source, SOURCE), (producer, PRODUCER['checkout'])):
        require(git(checkout, 'rev-parse', 'HEAD').decode().strip() == revision
            and not git(checkout, 'status', '--porcelain', '--untracked-files=no'), 'Wrong/modified checkout')
    for path in POLICY:
        require(blob(ROOT, consumer['checkout'], path) == blob(source, SOURCE, path)
            == blob(producer, PRODUCER['checkout'], path), 'Artifact acceptance policy changed: ' + path)
    paths = [*source.glob('app/java/com/gesher/app/AndroidKeyStore*.java'),
        *(source / 'tests/biometrics/keystore').rglob('*.java'), source / 'tools/test_keystore_fallback.py',
        source / 'tests/native/keystore_crypto_jni_test.c', source / 'compat/credentials/keystore_crypto.inc']
    inventory = {path.relative_to(source).as_posix(): dict(
        committed_sha256=hashlib.sha256(blob(source, SOURCE, path.relative_to(source).as_posix())).hexdigest(),
        compiler_input_sha256=digest(path)) for path in paths}
    selected = select()
    destination = receipts.new_destination(ROOT / 'keystore-inputs')
    receipts.download(selected[1], destination)
    require(sorted(path.name for path in destination.iterdir()) == ['coremod.zip', 'framework-classes.zip']
        and all(path.is_file() and not path.is_symlink() for path in destination.iterdir()), 'Unexpected compiler archive members')
    archives = {path.name: dict(sha256=digest(path), size=path.stat().st_size) for path in destination.iterdir()}
    identity = list(receipts.supplier_identity(selected))
    require(identity == list(receipts.supplier_identity(select())), 'Compiler supplier changed during transfer')
    receipts.receipt(PRODUCER, selected[1], selected[0])
    java = Path(os.environ['JAVA_HOME']) / 'bin'
    cl = shutil.which('cl')
    require(cl, 'Missing configured MSVC compiler')
    tools = {name: Path(path) for name, path in (('java', java / 'java.exe'), ('javac', java / 'javac.exe'),
        ('cl', cl), ('python', sys.executable))}
    require(all(path.is_file() for path in tools.values()), 'Missing actual host compiler')
    evidence = dict(scope='Actual new provider on Windows host JDK/DPAPI; old Android compiler ZIPs; no ART/boot/runtime qualification',
        consumer=consumer, source=SOURCE, retained_context=PRODUCER, supplier=identity,
        source_files=inventory, archives=archives, tools={name: dict(path=str(path), sha256=digest(path)) for name, path in tools.items()},
        java_version=subprocess.check_output([str(tools['java']), '-version'], stderr=subprocess.STDOUT, text=True),
        javac_version=subprocess.check_output([str(tools['javac']), '-version'], text=True),
        python_version=sys.version, msvc_version=os.environ.get('VCToolsVersion'))
    output = ROOT / 'keystore-component.log'
    command = [sys.executable, str(source / 'tools/test_keystore_fallback.py'), '--java-home', str(java.parent),
        '--framework-classes', str(destination / 'framework-classes.zip'), '--core-classes', str(destination / 'coremod.zip'), '--cxx', 'cl']
    (ROOT / 'keystore-component-context.json').write_text(json.dumps(evidence, indent=2) + '\n')
    with output.open('w', encoding='utf-8') as log:
        result = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT)
    print(output.read_text(encoding='utf-8', errors='replace'), end='', flush=True)
    require(all(digest(source / path) == value['compiler_input_sha256'] for path, value in inventory.items())
        and all(digest(destination / name) == value['sha256'] for name, value in archives.items()), 'Test inputs changed')
    require(identity == list(receipts.supplier_identity(select())), 'Compiler supplier changed during host contracts')
    receipts.check_run(consumer)
    receipts.check_checkout(consumer)
    evidence.update(test_exit=result.returncode, output_sha256=digest(output), command=command)
    (ROOT / 'keystore-component-context.json').write_text(json.dumps(evidence, indent=2) + '\n')
    sys.exit(result.returncode)


if __name__ == '__main__':
    main()
