"""Personal-fork UI diagnostic; old suppliers never acquire the consumer identity.

This checks the actual old supplier ledger with the unchanged receipt APIs,
then separately receipts newly compiled diagnostic Java. It is not a current
package, installed-runtime, WFP or installer qualification.
"""
import hashlib
import json
import os
from pathlib import Path
import shutil
import re
import struct
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/ci'))
import artifact_receipt as receipts

PRODUCER = dict(repo='palmoni5/gesher', repo_id='1478198422', head_repo='1478198422',
                run_id='46959597281', attempt='1', workflow='ci',
                head='8ff0fe0031f711d3e7c927b055664da54bcf2bc3',
                checkout='8ff0fe0031f711d3e7c927b055664da54bcf2bc3')
SOURCE = '6994cf90c1ca4a5aefae1ea98b3db8da4bcd161d'
MANIFEST = 'tools/ci/test_shard_artifacts.json'
POLICY = (MANIFEST, 'tools/ci/artifact_receipt.py', 'tools/ci/artifact_candidates.py',
          'tools/ci/github_read.py', 'tools/ci/github_jobs.py', 'tools/ci/receipt_identity.py',
          'tools/surface/download-verified-artifact.py', 'tools/surface/assemble-artifacts.py',
          'tools/web3/host_roles.py', 'tools/toolchain/selected_link.py',
          'tools/toolchain/prepare_host_pthread.py', 'tools/package/gesher.iss')
UI_PATHS = ('app', 'assets/webview-auth-extension', 'compat/webview', 'compat/hwui',
            'compat/ui', 'tests/apps/popupapp', 'tests/apps/webapp', 'tests/webview',
            'tests/windows/run-tests.ps1', 'tests/windows/test-shards.json',
            'tests/windows/helpers', 'tests/windows/graphics', 'tests/windows/webview',
            'tests/windows/clipboard', 'tests/windows/ime', 'tests/windows/app-window-lifetime.ps1',
            'tests/windows/tracks/30-graphics.ps1', 'tests/windows/tracks/31-angle.ps1',
            'tests/windows/tracks/32-fonts.ps1', 'tests/windows/tracks/36-popups.ps1',
            'tests/windows/tracks/37-webview.ps1', 'tests/windows/tracks/48-lifecycle.ps1',
            'tests/windows/tracks/50-services.ps1', 'tests/windows/tracks/51-windows3.ps1',
            'tests/windows/tracks/54-windows4.ps1', 'tools/boot-image', 'tools/web3',
            'tools/symbolize.py', 'tools/fonts', 'aosp.lock',
            'patches/frameworks/base')
CHANGED = {'app/java/com/gesher/app/webview/WebViewAuthBridge.java',
           'tests/apps/popupapp/java/com/gesher/popupapp/PopupActivity.java',
           'tests/webview/WebViewAuthBridgeTest.java'}
PRODUCTS = ('gesher-app.jar', 'gesher-app-classes.jar', 'popupapp.apk', 'build.prop',
            'ui-replay-compat.dex')
SCOPE = 'UI diagnostic only; older native/core/framework suppliers and fresh Java/boot; not current package, installed runtime, WFP or installer qualification'


def require(value, message):
    if not value:
        raise RuntimeError(message)


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT)


def sha(path):
    value = hashlib.sha256()
    with Path(path).open('rb') as stream:
        while chunk := stream.read(1024 * 1024):
            value.update(chunk)
    return value.hexdigest()


def blob(ref, relative):
    return git('show', f'{ref}:{relative}')


def context():
    require(os.environ.get('GITHUB_ACTIONS') == 'true'
            and os.environ.get('GITHUB_REPOSITORY') == PRODUCER['repo']
            and os.environ.get('GITHUB_REPOSITORY_ID') == PRODUCER['repo_id']
            and os.environ.get('GITHUB_EVENT_NAME') == 'workflow_dispatch'
            and os.environ.get('GITHUB_REF') == 'refs/heads/codex/pr644-ui-diagnostic'
            and os.environ.get('GITHUB_WORKFLOW') == 'pr644-ui-diagnostic',
            'Only the explicit personal-fork UI diagnostic may use this adapter')
    require(Path.cwd().resolve() == ROOT, 'Run from the real consumer checkout')
    value = receipts.context()
    receipts.check_run(value)
    require(not git('status', '--porcelain', '--untracked-files=no'), 'Tracked sources changed')
    return value


def source_proof(consumer):
    # These are immutable Git object comparisons, not descriptions of the PR.
    require(git('cat-file', '-t', PRODUCER['checkout']).strip() == b'commit',
            'Exact producer source ref missing')
    changed = set(git('diff', '--name-only', PRODUCER['checkout'], consumer['checkout'], '--',
                      *UI_PATHS).decode().splitlines())
    require(changed == CHANGED, f'Unexpected UI source differences: {sorted(changed)}')
    for relative in CHANGED:
        require(blob(SOURCE, relative) == blob(consumer['checkout'], relative),
                f'Diagnostic source changed: {relative}')
    policy = {}
    for relative in POLICY:
        raw = blob(PRODUCER['checkout'], relative)
        require(raw == blob(consumer['checkout'], relative), f'Acceptance policy changed: {relative}')
        require((ROOT / relative).read_bytes().replace(b'\r\n', b'\n') == raw.replace(b'\r\n', b'\n'),
                f'Checkout differs from committed policy: {relative}')
        policy[relative] = hashlib.sha256(raw).hexdigest()
    return dict(diagnostic_source=SOURCE, compared_paths=list(UI_PATHS),
                intended_differences={path: dict(old=hashlib.sha256(blob(PRODUCER['checkout'], path)).hexdigest(),
                                                new=hashlib.sha256(blob(consumer['checkout'], path)).hexdigest())
                                      for path in sorted(CHANGED)},
                unchanged_policy_sha256=policy)


def receive_one(value, name, producer, destination, *, bundle=False):
    receipts.check_run(value)
    job = receipts.select_producer(value, receipts.read_jobs(value), producer)
    endpoint = f"repos/{value['repo']}/actions/runs/{value['run_id']}/artifacts"
    item = receipts.select_supplier(value, receipts.read_artifacts(endpoint, name=name), name, job)
    destination = receipts.new_destination(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='ui-receive-', dir=destination.parent) as temporary:
        staging = Path(temporary) / 'supplier'
        receipts.download(item, staging)
        if bundle:
            raw = blob(PRODUCER['checkout'], MANIFEST)
            ledger = receipts.verify_bundle(staging, receipts.batch_manifest(raw), MANIFEST, raw, value)
        else:
            ledger = None
        current_job = receipts.select_producer(value, receipts.read_jobs(value), producer)
        current_item = receipts.select_supplier(value, receipts.read_artifacts(endpoint, name=name), name, current_job)
        receipts.check_run(value)
        require(receipts.supplier_identity((job, item)) == receipts.supplier_identity((current_job, current_item)),
                'Supplier identity changed during download')
        os.rename(staging, destination)
    receipts.receipt(value, item, job)
    return dict(supplier=receipts.supplier_identity((job, item)), ledger=ledger)


def write(path, value):
    Path(path).write_text(json.dumps(value, sort_keys=True, indent=2) + '\n', encoding='utf-8')


def receive():
    consumer = context()
    proof = source_proof(consumer)
    run = receipts.get_json(f"repos/{PRODUCER['repo']}/actions/runs/{PRODUCER['run_id']}")
    require(run.get('path') == '.github/workflows/ci.yml' and run.get('event') == 'workflow_dispatch'
            and run.get('status') == 'completed', 'Not the requested completed full producer')
    old = receive_one(PRODUCER, 'core-suppliers', 'core-suppliers', ROOT / 'ui-old/core', bundle=True)
    if os.environ['GITHUB_JOB'] == 'java':
        compiler = receive_one(PRODUCER, 'framework-classes', 'framework / framework', ROOT / 'ui-old/compiler')
        require({p.name for p in (ROOT / 'ui-old/compiler').iterdir()} == {'framework-classes.zip', 'coremod.zip'},
                'Unexpected compiler archive members')
    else:
        compiler = None
    receipts.check_run(consumer)
    write(ROOT / 'ui-old-context.json', dict(scope=SCOPE, consumer=consumer, producer=PRODUCER,
                                           source_proof=proof, core=old, compiler=compiler))


def expand(path, destination):
    # Linux only: preserve case-distinct Java class names byte for byte.
    require(sys.platform == 'linux', 'Compiler ZIPs must remain case sensitive')
    destination = Path(destination)
    require(not destination.exists(), 'Compiler destination already exists')
    destination.mkdir(parents=True)
    with zipfile.ZipFile(path) as archive:
        names = set()
        total = 0
        for item in archive.infolist():
            relative = Path(item.filename)
            require(not relative.is_absolute() and '..' not in relative.parts
                    and '\\' not in item.filename and item.filename not in names
                    and (item.external_attr >> 16) & 0o170000 != 0o120000,
                    'Unsafe or duplicate compiler member')
            names.add(item.filename)
            total += item.file_size
            require(len(names) <= 500000 and total <= 4 * 1024**3, 'Unbounded compiler archive')
            archive.extract(item, destination)


def java_receipt():
    consumer = context()
    proof = source_proof(consumer)
    directory = ROOT / 'ui-java'
    require({p.name for p in directory.iterdir()} == set(PRODUCTS), 'Unexpected Java products')
    source = ROOT / 'third_party/aosp/frameworks/base'
    metadata = dict(scope=SCOPE, consumer=consumer, producer=PRODUCER, source_proof=proof,
                    old_inputs=json.loads((ROOT / 'ui-old-context.json').read_text()),
                    aosp=dict(head=subprocess.check_output(['git', '-C', str(source), 'rev-parse', 'HEAD'], text=True).strip(),
                              tag=subprocess.check_output(['git', '-C', str(source), 'describe', '--tags', '--exact-match'], text=True).strip()),
                    annotation_sources=json.loads((ROOT / 'ui-annotation-sources.json').read_text()),
                    products={name: dict(sha256=sha(directory / name), size=(directory / name).stat().st_size)
                              for name in PRODUCTS})
    write(directory / 'ui-java-provenance.json', metadata)
    print('UI_REPLAY_JAVA ' + json.dumps(metadata, sort_keys=True), flush=True)


def source_filename(raw):
    """Read only JVM SourceFile metadata; no bytecode execution or annotation inference."""
    position = 0
    def take(size):
        nonlocal position
        require(size >= 0 and position + size <= len(raw), 'Truncated compiler class')
        value = raw[position:position + size]
        position += size
        return value
    def u2():
        return struct.unpack('>H', take(2))[0]
    def u4():
        return struct.unpack('>I', take(4))[0]
    require(u4() == 0xcafebabe, 'Invalid compiler class')
    take(4)
    count = u2()
    pool = {}
    index = 1
    while index < count:
        tag = take(1)[0]
        if tag == 1:
            pool[index] = take(u2()).decode('utf-8', errors='replace')
        elif tag in (3, 4, 9, 10, 11, 12, 17, 18):
            take(4)
        elif tag in (5, 6):
            take(8)
            index += 1
        elif tag in (7, 8, 16, 19, 20):
            take(2)
        elif tag == 15:
            take(3)
        else:
            raise RuntimeError('Unexpected compiler constant pool tag')
        index += 1
    take(6)
    take(2 * u2())
    for _ in range(2):
        for _ in range(u2()):
            take(6)
            for _ in range(u2()):
                take(2)
                take(u4())
    result = None
    for _ in range(u2()):
        name = pool.get(u2())
        length = u4()
        if name == 'SourceFile':
            require(length == 2 and result is None, 'Invalid SourceFile attribute')
            result = pool.get(u2())
        else:
            take(length)
    require(position == len(raw), 'Trailing class data')
    return result


def annotation_sources():
    context()
    compiler = ROOT / 'ui-compiler/framework'
    known = set()
    for file in compiler.rglob('*.class'):
        name = source_filename(file.read_bytes())
        if name and name.endswith('.java'):
            require('/' not in name and '\\' not in name and name not in ('.', '..'), 'Invalid source filename')
            known.add((file.relative_to(compiler).parent / name).as_posix())
    require(len(known) > 1000, 'Compiler source metadata missing')
    source = ROOT / 'third_party/aosp/frameworks/base'
    destination = ROOT / 'ui-aosp/frameworks/base'
    metadata = copy_source_inputs(source, destination, known)
    write(ROOT / 'ui-annotation-sources.json', metadata)


def copy_source_inputs(source, destination, known):
    """Copy real Java/location inputs, never follow an unpinned source link."""
    source, destination = Path(source), Path(destination)
    require(not destination.exists(), 'Annotation source destination already exists')
    selected, ordinary, links = {}, {}, {}
    excluded_regular = 0
    location_roots = ('location/java', 'location/lib/java')

    def link_record(file, relative):
        lexical = os.readlink(file)
        links[relative] = dict(target=lexical, target_sha256=hashlib.sha256(os.fsencode(lexical)).hexdigest())
        return links[relative]

    for directory, dirs, files in os.walk(source):
        dirs[:] = [name for name in dirs if name != '.git']
        for name in list(dirs):
            file = Path(directory) / name
            if not file.is_symlink():
                continue
            relative = file.relative_to(source).as_posix()
            record = link_record(file, relative)
            # Files.walk/find do not recurse through child directory links.
            # A linked location input root, however, would be read explicitly.
            require(not any(root == relative or root.startswith(relative + '/') for root in location_roots),
                    f'Required linked app-build directory needs a pinned dependency: {relative}')
            record['disposition'] = 'excluded directory link; no source traversal'
            dirs.remove(name)
        for name in files:
            file = Path(directory) / name
            relative = file.relative_to(source)
            relative_text = relative.as_posix()
            needed = file.suffix == '.java' or (file.suffix == '.aidl' and relative_text.startswith('location/java/'))
            if file.is_symlink():
                record = link_record(file, relative_text)
                require(not any(root == relative_text or root.startswith(relative_text + '/') for root in location_roots),
                        f'Required linked app-build directory needs a pinned dependency: {relative_text}')
                if not needed:
                    record['disposition'] = 'excluded; not a Java/location input read by app/build.sh'
                    continue
                # Only the same real, already pinned project may satisfy a
                # required linked source. Never open an escaping/dangling target.
                try:
                    resolved = file.resolve(strict=True)
                except (OSError, RuntimeError):
                    raise RuntimeError(f'Required linked app-build source needs a pinned dependency: {relative_text}') from None
                require(resolved.is_relative_to(source.resolve()) and resolved.is_file(),
                        f'Required linked app-build source needs a pinned dependency: {relative_text}')
                record['disposition'] = 'copied real bytes from the same pinned project'
                file = resolved
            elif not needed:
                excluded_regular += 1
                continue
            # These are actual source bytes app/build.sh's Java annotation
            # scan or location/provider fallback can consume. Native C headers
            # and other unused project resources are not inputs to this build.
            raw = file.read_bytes()
            annotation = relative.suffix == '.java' and b'@ChangeId' in raw
            if annotation:
                package = re.search(rb'^\s*package\s+([\w.]+)\s*;', raw, re.MULTILINE)
                if not package:
                    continue
                key = package[1].decode('ascii').replace('.', '/') + '/' + relative.name
                if key not in known:
                    require(not any(relative_text.startswith(root + '/') for root in location_roots),
                            f'Required location source has unmatched annotation coverage: {relative_text}')
                    continue
            target = destination / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(file, target)
            (selected if annotation else ordinary)[relative.as_posix()] = hashlib.sha256(raw).hexdigest()
    require(selected, 'No real compiler-matched ChangeId annotation sources')
    return dict(selection='actual sealed compiler SourceFile metadata; unchanged patched pinned source bytes',
                source_file_keys=len(known), files=selected,
                ordinary_files_preserved=len(ordinary),
                ordinary_manifest_sha256=hashlib.sha256(json.dumps(ordinary, sort_keys=True).encode()).hexdigest(),
                excluded_non_source_regular_files=excluded_regular, source_links=links)


def verify_provenance_identity(provenance, consumer):
    require(provenance['consumer'] == consumer, 'Java consumer provenance identity mismatch')
    require(provenance['producer'] == PRODUCER, 'Java older-producer provenance identity mismatch')
    require(provenance['source_proof'] == source_proof(consumer), 'Java source proof mismatch')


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
    spec = importlib.util.spec_from_file_location('ui_old_vm_roles', ROOT / 'tools/web3/host_roles.py')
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
    print('UI_REPLAY_OLDER_VM ' + json.dumps(dict(scope=SCOPE, producer=expected,
          executable_sha256=role['executable_sha256'], map_sha256=role['executable_map_sha256']), sort_keys=True))


def assemble():
    consumer = context()
    source_proof(consumer)
    fresh = receive_one(consumer, 'pr644-ui-java', 'java', ROOT / 'ui-fresh')
    directory = ROOT / 'ui-fresh'
    require({p.name for p in directory.iterdir()} == {*PRODUCTS, 'ui-java-provenance.json'},
            'Unexpected fresh Java archive members')
    provenance = json.loads((directory / 'ui-java-provenance.json').read_text())
    verify_provenance_identity(provenance, consumer)
    for name in PRODUCTS:
        require(provenance['products'][name] == dict(sha256=sha(directory / name), size=(directory / name).stat().st_size),
                f'New Java bytes differ: {name}')
    specs = receipts.batch_manifest(blob(PRODUCER['checkout'], MANIFEST))
    # Original reviewed owner ordering and prefixes; the old boot remains intact
    # only until the before/after compatibility comparison has used it.
    for spec in specs:
        command = [sys.executable, 'tools/surface/assemble-artifacts.py', '--source',
                   f"ui-old/core/artifacts/{spec['destination']}", '--destination', 'dist',
                   '--ledger', 'ui-old-owners.json', '--owner', spec['destination']]
        prefix = {'libs_tests': 'libs-tests', 'art_gtests': 'art-gtests', 'native2': 'native2'}.get(spec['destination'])
        if prefix:
            command += ['--prefix', prefix]
        subprocess.run(command, check=True)
    verify_old_vm(ROOT / 'dist', ROOT / 'ui-old/core/artifacts/windows_x64')
    write(ROOT / 'ui-fresh-context.json', dict(scope=SCOPE, supplier=fresh, provenance=provenance))


if __name__ == '__main__':
    command = sys.argv[1]
    if command == 'receive':
        receive()
    elif command == 'expand':
        context()
        expand(ROOT / 'ui-old/compiler/framework-classes.zip', ROOT / 'ui-compiler/framework')
        expand(ROOT / 'ui-old/compiler/coremod.zip', ROOT / 'ui-compiler/coremod')
    elif command == 'java-receipt':
        java_receipt()
    elif command == 'annotation-sources':
        annotation_sources()
    elif command == 'assemble':
        assemble()
    else:
        raise RuntimeError('Unknown closed diagnostic operation')
