"""Fork-only mixed-runtime startup diagnostic; never a canonical runtime receipt.

Only the authority, standalone admission, source-ACL and raw-DNS fixtures are built from CURRENT.
Every other runtime member retains its historical full-workflow producer and
attempt. Existing receipt/digest/archive/assembly acceptance code is unchanged.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

from installer_component import ROOT, UNCHANGED, committed, git, receipts, require
from filesystem_helper import LLVM_ARCHIVE_SHA256, digest
import github_jobs as jobs_api

CURRENT = '6e7ecd72423cef6517d4b0346797fd7523d23f86'
RETAINED = 'a719ab1241f9032a1fa8da22759923b07c948911'
RUN = '47016710811'
WORKFLOW = 'pr644-runtime-startup-diagnostic'
ARTIFACT = 'pr644-current-runtime-components'
TARGETS = ('gesher-usb-authority', 'binder_protected_admission_test', 'private_system_view_acl_test',
           'raw_dns_probe', 'raw_dns_transport_test', 'gesher-filesystem-host', 'desktop_filesystem_host_test', 'binderd')
ATTEMPTS = {'windows-x64': 1, 'graphics': 1, 'angle': 1, 'arm64': 1,
            'framework': 2, 'boot-image': 2, 'media': 2, 'filesystem-tools': 2}
RECIPE = 'cmake/aosp/servicemanager.cmake'
WRAPPER = '.github/ci-diagnostics/runtime-build/CMakeLists.txt'
PE_FORBIDDEN = r'Name: (USER32|SHELL32|WS2_32|FWPUCLNT)\.dll'
SOURCE = ROOT / 'diagnostic-source'
OLD = ROOT / 'producer-source'


def save(name, value):
    (ROOT / name).write_text(json.dumps(value, indent=2) + '\n', encoding='utf-8')


def base():
    require(os.environ.get('GITHUB_ACTIONS') == 'true'
            and os.environ.get('GITHUB_REPOSITORY') == 'palmoni5/gesher'
            and os.environ.get('GITHUB_REPOSITORY_ID') == '1478198422'
            and os.environ.get('GITHUB_EVENT_NAME') == 'workflow_dispatch'
            and os.environ.get('GITHUB_REF') == 'refs/heads/codex/ci-pr644-startup-diagnostics'
            and os.environ.get('GITHUB_WORKFLOW') == WORKFLOW,
            'Wrong fork-only startup diagnostic context')
    require(Path.cwd().resolve() == ROOT, 'Wrong component checkout')
    context = receipts.context()
    receipts.check_run(context)
    require(not git(ROOT, 'status', '--porcelain', '--untracked-files=no'), 'Modified component sources')
    for path, revision in ((SOURCE, CURRENT), (OLD, RETAINED)):
        require(git(path, 'rev-parse', 'HEAD').decode().strip() == revision
                and not git(path, 'status', '--porcelain', '--untracked-files=no'), 'Wrong/modified secondary checkout')
    # Do not fork the security-sensitive artifact acceptance/assembly policy.
    for relative in UNCHANGED:
        require(committed(ROOT, context['checkout'], relative) == committed(OLD, RETAINED, relative),
                'Retained artifact acceptance policy differs: ' + relative)
    return context


def binder_recipe():
    raw = committed(SOURCE, CURRENT, RECIPE)
    start = raw.index(b'add_executable(binder_protected_admission_test EXCLUDE_FROM_ALL\n')
    end = raw.index(b'\n\nadd_executable(', start)
    return raw[start:end] + b'\n'

def broker_recipe():
    # Core target only. media.cmake's audio object/link/include/define
    # augmentation is explicitly excluded, hashed and never qualified here.
    raw = committed(SOURCE, CURRENT, RECIPE)
    start = raw.index(b'add_executable(binderd ')
    end = raw.index(b'\n\nadd_executable(binder_protected_admission_test', start)
    return raw[start:end] + b'\n'


def dns_recipes():
    raw = committed(SOURCE, CURRENT, RECIPE)
    result = {}
    for target in TARGETS[3:5]:
        start = raw.index(b'add_executable(' + target.encode() + b' EXCLUDE_FROM_ALL')
        end = raw.index(b'\n\nadd_executable(', start)
        result[target] = raw[start:end] + b'\n'
    require(b'add_dependencies(binder_protected_admission_test raw_dns_probe)\n' in result['raw_dns_probe'],
            'Actual admission/probe dependency changed')
    return result


def filesystem_recipe():
    raw = committed(SOURCE, CURRENT, 'cmake/aosp/media.cmake')
    start = raw.index(b'add_executable(desktop_filesystem_host_test EXCLUDE_FROM_ALL\n')
    end = raw.index(b'add_dependencies(desktop_filesystem_host_test gesher-filesystem-host)\n', start)
    return raw[start:end] + b'add_dependencies(desktop_filesystem_host_test gesher-filesystem-host)\n'


def source_proof(checkout):
    recipe = binder_recipe()
    dns = dns_recipes()
    wrapper = committed(ROOT, checkout, WRAPPER)
    root_cmake = committed(SOURCE, CURRENT, 'CMakeLists.txt')
    media_recipe = committed(SOURCE, CURRENT, 'cmake/aosp/media.cmake')
    for augmentation in (b'target_link_libraries(binderd PRIVATE gesher_media_audio)',
                         b'target_include_directories(binderd PRIVATE ${_media}/audio)',
                         b'target_compile_definitions(binderd PRIVATE GESHER_AUDIO_RENDER_BROKER=1)'):
        require(media_recipe.count(augmentation) == 1, 'Production Binder audio augmentation changed')
    for command in ('add_compile_definitions', 'add_compile_options'):
        pattern = rb'\b' + command.encode() + rb'\((.*?)\)'
        require(re.search(pattern, root_cmake, re.S).group(1) == re.search(pattern, wrapper, re.S).group(1),
                'Compiler defaults differ from production')
    guard = ('''          "$GESHER_BUILD_LLVM/bin/llvm-readobj" --coff-imports out/raw_dns_probe.exe > out/raw_dns_probe.imports.txt
          cat out/raw_dns_probe.imports.txt
          if grep -Ei 'PATTERN' out/raw_dns_probe.imports.txt; then
            echo 'Raw DNS caller probe acquired desktop or native network imports' >&2
            exit 1
          fi
'''.replace('PATTERN', PE_FORBIDDEN)).encode()
    require(committed(SOURCE, CURRENT, '.github/workflows/ci.yml').count(guard) == 1,
            'Actual production raw-DNS PE import guard changed')
    authority = committed(SOURCE, CURRENT, 'compat/usb_storage/CMakeLists.txt')
    source_lists = {}
    for target, raw in ((TARGETS[0], authority), (TARGETS[1], recipe), (TARGETS[2], authority),
                        (TARGETS[3], dns[TARGETS[3]]), (TARGETS[4], dns[TARGETS[4]]),
                        (TARGETS[5], authority), (TARGETS[6], filesystem_recipe()), (TARGETS[7], broker_recipe())):
        args = re.search(rb'add_executable\(' + target.encode() + rb'\s+(.*?)\)', raw, re.S).group(1).decode().split()
        paths = []
        for entry in args:
            if entry == 'EXCLUDE_FROM_ALL':
                continue
            entry = entry.replace('${CMAKE_SOURCE_DIR}', str(SOURCE)).replace('${CMAKE_CURRENT_LIST_DIR}', str(SOURCE / 'compat/usb_storage'))
            paths.append((SOURCE / 'compat/usb_storage' / entry).resolve())
        source_lists[target] = paths
    require(tuple(map(len, source_lists.values())) == (27, 9, 3, 1, 1, 6, 1, 12), 'Production source lists changed')
    pending = [path for paths in source_lists.values() for path in paths]
    pending += [SOURCE / 'compat/usb_storage/protected_runtime.manifest']
    closure = {}
    inactive = (b'#ifdef GESHER_AUDIO_RENDER_BROKER\n#include "brokered_audio.h"\n#include "shared_state.h"\n#endif\n',
                b'#ifdef GESHER_CAMERA_BROKER_HOST\n#include "brokered_camera.h"\n#endif\n')
    while pending:
        path = pending.pop()
        relative = path.relative_to(SOURCE).as_posix()
        if relative in closure:
            continue
        raw = committed(SOURCE, CURRENT, relative)
        closure[relative] = hashlib.sha256(raw).hexdigest()
        scanned = raw
        if relative == 'compat/binder/binderd.cc':
            for block in inactive:
                require(scanned.count(block) == 1, 'Inactive media include guard changed')
                scanned = scanned.replace(block, b'', 1)
        for local, public in re.findall(r'^\s*#\s*include\s*(?:"([^"]+)"|<(gesher/[^>]+)>)', scanned.decode(), re.M):
            include = (path.parent / local if local else SOURCE / 'compat/posix/include' / public).resolve()
            require(include.is_relative_to(SOURCE) and include.is_file(), 'Unresolved project include: ' + str(include))
            pending.append(include)
    return dict(source=CURRENT, target_sources={name: [path.relative_to(SOURCE).as_posix() for path in paths]
                for name, paths in source_lists.items()}, source_header_sha256=closure,
                binder_recipe_sha256=hashlib.sha256(recipe).hexdigest(), wrapper_sha256=hashlib.sha256(wrapper).hexdigest(),
                broker_recipe_sha256=hashlib.sha256(broker_recipe()).hexdigest(),
                binder_core_only=True, excluded_production_audio_recipe_sha256=hashlib.sha256(media_recipe).hexdigest(),
                dns_recipe_sha256={name:hashlib.sha256(raw).hexdigest() for name,raw in dns.items()},
                raw_dns_pe_guard_sha256=hashlib.sha256(guard).hexdigest(),
                inactive_media_include_blocks_sha256=[hashlib.sha256(block).hexdigest() for block in inactive],
                authority_cmake_sha256=hashlib.sha256(authority).hexdigest(),
                filesystem_recipe_sha256=hashlib.sha256(filesystem_recipe()).hexdigest(),
                toolchain_sha256=hashlib.sha256(committed(SOURCE, CURRENT, 'cmake/toolchain-llvm-mingw.cmake')).hexdigest())


def build(context):
    require(os.environ['GITHUB_JOB'] == 'build-components', 'Wrong build job')
    proof = source_proof(context['checkout'])
    tag = '20261006'
    name = f'llvm-mingw-{tag}-ucrt-ubuntu-22.04-x86_64.tar.xz'
    release = receipts.get_json(f'repos/mstorsjo/llvm-mingw/releases/tags/{tag}')
    matches = [asset for asset in release['assets'] if asset['name'] == name]
    require(release['tag_name'] == tag and len(matches) == 1, 'Compiler asset missing/ambiguous')
    asset = matches[0]
    require(asset['digest'] == 'sha256:' + LLVM_ARCHIVE_SHA256
            and asset['browser_download_url'] == f'https://github.com/mstorsjo/llvm-mingw/releases/download/{tag}/{name}',
            'Compiler identity changed')
    subprocess.run(['gh', 'release', 'download', tag, '--repo', 'mstorsjo/llvm-mingw', '--pattern', name], check=True)
    require(digest(ROOT / name) == LLVM_ARCHIVE_SHA256, 'Compiler bytes mismatch')
    sdk = ROOT / 'diagnostic-toolchain'
    sdk.mkdir()
    subprocess.run(['tar', '-xJf', name, '-C', str(sdk)], check=True)
    compiler = sdk / name.removesuffix('.tar.xz')
    require(b'tag android-16.0.0_r4\n' in committed(SOURCE, CURRENT, 'aosp.lock'), 'Unexpected AOSP pin')
    bionic = ROOT / 'diagnostic-aosp/bionic'
    subprocess.run(['git', 'clone', '--depth', '1', '--branch', 'android-16.0.0_r4',
                    'https://android.googlesource.com/platform/bionic', str(bionic)], check=True)
    aosp_revision = git(bionic, 'rev-parse', 'HEAD').decode().strip()
    require(git(bionic, 'rev-parse', 'android-16.0.0_r4^{commit}').decode().strip() == aosp_revision
            and not git(bionic, 'status', '--porcelain'), 'Modified or unpinned bionic headers')
    generated = ROOT / 'diagnostic-binder-target.cmake'
    generated.write_bytes((broker_recipe() + b'\n' + binder_recipe() + b'\n' + b'\n'.join(dns_recipes().values()) + b'\n' + filesystem_recipe()).replace(
        b'${CMAKE_SOURCE_DIR}', b'${GESHER_SOURCE}'))
    output = ROOT / 'diagnostic-build'
    subprocess.run(['cmake', '-G', 'Ninja', '-S', str(ROOT / '.github/ci-diagnostics/runtime-build'), '-B', str(output),
                    '-DCMAKE_TOOLCHAIN_FILE=' + str(SOURCE / 'cmake/toolchain-llvm-mingw.cmake'),
                    '-DGESHER_SOURCE=' + str(SOURCE), '-DGESHER_BINDER_RECIPE=' + str(generated),
                    '-DAOSP_DIR=' + str(bionic.parent), '-DLLVM_MINGW=' + str(compiler),
                    '-DCMAKE_BUILD_TYPE=RelWithDebInfo', '-DCMAKE_EXPORT_COMPILE_COMMANDS=ON'], check=True)
    subprocess.run(['cmake', '--build', str(output), '--target', *TARGETS, '--verbose'], check=True)
    commands = [entry for entry in json.loads((output / 'compile_commands.json').read_text())
                if any(target + '.dir' in entry['command'] for target in TARGETS)]
    require(len([entry for entry in commands if Path(entry['file']).suffix != '.rc']) == 59 and len(commands) == 60,
            'Expected 26 authority C++ +9 admission +3 source-ACL +2 raw-DNS +7 filesystem +12 broker compilations, plus one RC')
    for target in TARGETS:
        actual = sorted(str(Path(entry['file']).resolve()) for entry in commands if target + '.dir' in entry['command'])
        expected = sorted(str((SOURCE / path).resolve()) for path in proof['target_sources'][target])
        require(actual == expected, 'Actual compiler commands differ from committed target sources: ' + target)
    require(all('GESHER_AUDIO_RENDER_BROKER' not in entry['command'] and 'GESHER_CAMERA_BROKER_HOST' not in entry['command']
                for entry in commands), 'Inactive media includes were enabled')
    probe_imports = subprocess.check_output([str(compiler / 'bin/llvm-readobj'), '--coff-imports',
        str(output / 'raw_dns_probe.exe')], text=True)
    print(probe_imports, end='', flush=True)
    require('Format: COFF-x86-64' in probe_imports and not re.search(
        PE_FORBIDDEN, probe_imports, re.I),
        'Actual raw DNS caller probe acquired desktop/native-network PE imports')
    supplier = ROOT / 'runtime-component'
    supplier.mkdir()
    executables = {}
    for target in TARGETS:
        file = output / (target + '.exe')
        require(file.is_file(), 'Missing actual component output')
        shutil.copy2(file, supplier / file.name)
        executables[file.name] = dict(sha256=digest(file), size=file.stat().st_size)
    save('runtime-component/provenance.json', dict(scope='Current authority and Binder CORE WITHOUT production audio augmentation; standalone admission, NTFS source-ACL and raw-DNS fixtures only; no complete native Binder or current runtime qualification',
        consumer=context, proof=proof, compiler_asset={key: asset[key] for key in ('id', 'name', 'digest', 'size')},
        bionic=dict(tag='android-16.0.0_r4', revision=aosp_revision), compile_commands=commands, executables=executables,
        raw_dns_probe_imports=dict(text=probe_imports, sha256=hashlib.sha256(probe_imports.encode()).hexdigest())))
    receipts.check_run(context)
    receipts.check_checkout(context)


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


def read_historical_jobs(context):
    # This transport exception is restricted to the explicitly retained run.
    # Producer/source/attempt/artifact selection below stays canonical.
    expected = dict(repo='palmoni5/gesher', repo_id='1478198422', head_repo='1478198422',
                    run_id=RUN, head=RETAINED, checkout=RETAINED, workflow='ci')
    require(all(context.get(key) == value for key, value in expected.items()) and
            context.get('attempt') in ('1', '2'), 'Wrong fixed historical jobs context')
    endpoint = f'repos/palmoni5/gesher/actions/runs/{RUN}/attempts/{context["attempt"]}/jobs'

    def snapshot(endpoint):
        total, rows, seen = None, [], set()
        for page in range(1, 5):
            value = receipts.get_json(f'{endpoint}?per_page=25&page={page}')
            count, items = jobs_api._validated(value, 25)
            for job in items:
                identity = job.get('id') if isinstance(job, dict) else None
                if type(identity) is not int or identity <= 0 or identity in seen:
                    raise jobs_api.GitHubReadError('Invalid or repeated job identity')
                seen.add(identity)
            if total is not None and count != total:
                raise jobs_api._InventoryChanged('Historical inventory count changed')
            total = count
            rows.extend(items)
            if len(rows) != min(25 * page, total):
                raise jobs_api._InventoryChanged('Incomplete historical page')
            if len(rows) == total:
                return {'total_count': total, 'jobs': rows}
        raise jobs_api.GitHubReadError('Incomplete historical inventory')

    return jobs_api._consistent_snapshot(endpoint, snapshot)


def select(context, specs):
    jobs = read_historical_jobs(context) if context['run_id'] == RUN else receipts.read_jobs(context)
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


def verify_current_files(context):
    component = ROOT / 'runtime-component'
    require(component.is_dir() and not component.is_symlink(), 'Missing/linked current component directory')
    require(sorted(path.name for path in component.iterdir()) == sorted(['provenance.json'] + [target + '.exe' for target in TARGETS]),
            'Unexpected component members')
    require(all(path.is_file() and not path.is_symlink() for path in component.iterdir()), 'Linked/nonregular current component member')
    provenance = json.loads((component / 'provenance.json').read_text())
    require(provenance['consumer'] == context and provenance['proof'] == source_proof(context['checkout']), 'Current component source/context mismatch')
    for name, metadata in provenance['executables'].items():
        file = component / name
        require(metadata == dict(sha256=digest(file), size=file.stat().st_size), 'Component executable bytes changed')
    require(set(provenance['executables']) == {target + '.exe' for target in TARGETS}, 'Component executable inventory differs')
    return provenance


def stage_current(context):
    require(os.environ['GITHUB_JOB'] == 'runtime', 'Wrong Windows consumer job')
    # Current native qualification must not wait for any historical downloads.
    component_spec = [dict(name=ARTIFACT, producer='build-components')]
    current = select(context, component_spec)
    receipts.download(current[ARTIFACT][1], ROOT / 'runtime-component')
    provenance = verify_current_files(context)
    identity = list(receipts.supplier_identity(current[ARTIFACT]))
    require(identity == list(receipts.supplier_identity(select(context, component_spec)[ARTIFACT])),
            'Current component supplier changed')
    receipts.receipt(context, current[ARTIFACT][1], current[ARTIFACT][0])
    receipts.check_run(context)
    receipts.check_checkout(context)
    save('startup-current-component-context.json', dict(
        scope='Current five native component fixtures only; no historical runtime or whole-current-runtime qualification',
        consumer=context, component=identity, component_provenance=provenance))


def revalidate_current(context):
    evidence = json.loads((ROOT / 'startup-current-component-context.json').read_text())
    require(evidence['consumer'] == context and evidence['component_provenance'] == verify_current_files(context),
            'Previously authenticated current component context/bytes changed')
    current = select(context, [dict(name=ARTIFACT, producer='build-components')])
    require(evidence['component'] == list(receipts.supplier_identity(current[ARTIFACT])),
            'Previously authenticated current supplier identity changed')
    return evidence


def stage_historical(context):
    require(os.environ['GITHUB_JOB'] == 'runtime', 'Wrong Windows consumer job')
    evidence = revalidate_current(context)
    specs = receipts.batch_manifest(committed(OLD, RETAINED, 'tools/ci/package_artifacts.json'))
    specs.append(dict(name='filesystem-tools', producer='exec / exec', destination='filesystem_tools'))
    require({spec['name'] for spec in specs} == set(ATTEMPTS), 'Retained supplier role inventory changed')
    all_selected, contexts = {}, {}
    for attempt in (1, 2):
        original = historical(attempt)
        subset = [spec for spec in specs if ATTEMPTS[spec['name']] == attempt]
        selected = select(original, subset)
        for spec in subset:
            receipts.download(selected[spec['name']][1], ROOT / 'retained-suppliers' / spec['destination'])
        again = select(historical(attempt), subset)
        require(all(receipts.supplier_identity(selected[name]) == receipts.supplier_identity(again[name]) for name in selected),
                'Historical supplier changed during transfer')
        for name in selected:
            all_selected[name] = receipts.supplier_identity(selected[name])
            contexts[name] = original
            receipts.receipt(original, selected[name][1], selected[name][0])
    receipts.check_run(context)
    receipts.check_checkout(context)
    require(revalidate_current(context) == evidence, 'Current component changed during historical acquisition')
    save('startup-component-context.json', dict(scope='MIXED diagnostic: retained runtime plus current authority; no current whole-runtime qualification',
        consumer=context, component=evidence['component'], component_provenance=evidence['component_provenance'],
        retained_contexts=contexts, retained_suppliers=all_selected))


def overlay(context):
    # The production assembler has already produced the unchanged original
    # owner ledger. Keep it verbatim; record this one replacement separately.
    target = ROOT / 'dist/gesher-usb-authority.exe'
    replacement = ROOT / 'runtime-component/gesher-usb-authority.exe'
    evidence = json.loads((ROOT / 'startup-component-context.json').read_text())
    require(evidence['consumer'] == context and evidence['component_provenance']['executables'][replacement.name]
            == dict(sha256=digest(replacement), size=replacement.stat().st_size), 'Current authority changed before overlay')
    require(target.is_file() and not target.is_symlink(), 'Retained authority missing or linked')
    previous = dict(sha256=digest(target), size=target.stat().st_size)
    ledger = (ROOT / 'retained-owners.json').read_bytes()
    shutil.copy2(replacement, target)
    require((ROOT / 'retained-owners.json').read_bytes() == ledger, 'Retained owner ledger rewritten')
    save('startup-authority-overlay.json', dict(scope='One explicit current authority overlay; retained runtime identities unchanged',
        path=target.relative_to(ROOT).as_posix(), retained=previous, current_source=CURRENT,
        current=evidence['component_provenance']['executables'][replacement.name], retained_owner_ledger_sha256=hashlib.sha256(ledger).hexdigest()))


if __name__ == '__main__':
    require(len(sys.argv) == 2 and sys.argv[1] in ('build', 'stage-current', 'stage-historical', 'overlay'),
            'Pass build|stage-current|stage-historical|overlay')
    globals()[sys.argv[1].replace('-', '_')](base())
