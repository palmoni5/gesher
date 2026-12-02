"""Build the real missing helper as a separately identified component supplier."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / '.github/ci-diagnostics'))
from installer_component import PRODUCER, committed, git, receipts, require

BUILD_TARGETS = ('gesher-filesystem-host', 'native_network_policy_test',
                 'compiler_admission_test', 'private_data_migration_test')
OUTPUT_FIXES = tuple(f'set_target_properties({target} PROPERTIES\n'
                    '  RUNTIME_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}")\n'
                    for target in BUILD_TARGETS)
FIXTURE_DECLARATION = b"""#ifdef GESHER_BINDER_PEER_FIXTURE
// Isolated native fixture observation; ordinary builds expose no test API.
size_t LocalPairEndpointCountForFixture();
#endif
"""
TARGET_FILE = 'compat/usb_storage/CMakeLists.txt'
HELPER_SOURCE = 'f3fcaab1ab391f3c0de4d05ed954fc0aa21dd1b9'
LLVM_ARCHIVE_SHA256 = '5f9c6ed95b2d4bdb2869a488c5fd5857fbdabcf288a0aa3eb1da43f6a08d8ab4'
# Exact reviewed WFP enumeration/type and user/package-intersection repairs, with kernel controls.
INTENTIONAL_DELTAS = {
    'compat/usb_storage/native_network_policy.cc': dict(before='de210049250381f5d5df289330db73f9bc3d29f616da130f1a377de9296af2ab', after='6560928f18f89b7c9b1475c1cdd5941a08a7aab012d0949ae82addf90a0d7a97'),
    'tests/native/native_network_policy_test.cc': dict(before='1ee1d1752b0b33500819aca76096af7908e7d9344761b1b233a797348cc175a0', after='da9ede2fb553988741b4ac9dce16aaaf2ac258f868cfc5de19ba36df3e9a6fd0'),
}



def digest(path):
    result = hashlib.sha256()
    with Path(path).open('rb') as stream:
        while part := stream.read(1024 * 1024):
            result.update(part)
    return result.hexdigest()


def source_proof(context):
    old = ROOT / 'producer-source'
    require(git(old, 'rev-parse', 'HEAD').decode().strip() == PRODUCER['checkout'],
            'Wrong secondary producer source')
    source = ROOT / 'helper-source'
    require(git(source, 'rev-parse', 'HEAD').decode().strip() == HELPER_SOURCE
            and not git(source, 'status', '--porcelain', '--untracked-files=no'), 'Wrong or modified helper source')
    before = committed(old, PRODUCER['checkout'], TARGET_FILE)
    after = committed(source, HELPER_SOURCE, TARGET_FILE)
    recipe = after
    for fix in OUTPUT_FIXES:
        require(recipe.count(fix.encode()) == 1, 'Expected exact output-directory correction')
        recipe = recipe.replace(fix.encode(), b'', 1)
    native_link = b'target_link_libraries(native_network_policy_test PRIVATE fwpuclnt iphlpapi ws2_32 advapi32 userenv bcrypt ole32 shell32 uuid netapi32)'
    original_link = native_link.replace(b' uuid netapi32)', b' uuid)')
    require(recipe.count(native_link) == 1 and before.count(original_link) == 1,
            'Expected exact test-only NetUser account fixture link addition')
    recipe = recipe.replace(native_link, original_link, 1)
    require(recipe == before, 'Targets changed beyond four output directories and test-only netapi32')
    for relative in ('CMakeLists.txt', 'cmake/toolchain-llvm-mingw.cmake'):
        require(committed(old, PRODUCER['checkout'], relative) == committed(source, HELPER_SOURCE, relative),
                'Production root compiler defaults changed')
    root_cmake = (source / 'CMakeLists.txt').read_text()
    wrapper = (ROOT / '.github/ci-diagnostics/filesystem-helper/CMakeLists.txt').read_text()
    for command in ('add_compile_definitions', 'add_compile_options'):
        pattern = rf'{command}\((.*?)\)'
        require(re.search(pattern, root_cmake, re.S).group(1) == re.search(pattern, wrapper, re.S).group(1),
                'Standalone defaults differ from production root')
    pending = []
    source_counts = {}
    for target in BUILD_TARGETS:
        source_args = re.search(r'add_executable\(' + re.escape(target) + r'\s+(.*?)\)', after.decode(), re.S).group(1).split()
        source_args = [entry for entry in source_args if entry != 'EXCLUDE_FROM_ALL']
        source_counts[target] = len(source_args)
        for entry in source_args:
            entry = entry.replace('${CMAKE_CURRENT_LIST_DIR}', str(source / 'compat/usb_storage'))
            pending.append((source / 'compat/usb_storage' / entry).resolve())
    require(source_counts == dict(zip(BUILD_TARGETS, (6, 3, 2, 1))), 'Unexpected production target source list')
    closure = {}
    while pending:
        path = pending.pop()
        relative = path.relative_to(source).as_posix()
        if relative in closure:
            continue
        raw = committed(source, HELPER_SOURCE, relative)
        prior = committed(old, PRODUCER['checkout'], relative)
        intentional = INTENTIONAL_DELTAS.get(relative)
        if intentional:
            require(hashlib.sha256(prior).hexdigest() == intentional['before']
                    and hashlib.sha256(raw).hexdigest() == intentional['after'],
                    'Intentional production fix differs from its exact reviewed before/after source')
        else:
            require(raw == prior or (relative == 'compat/binder/loopback_relay.h'
                    and raw.count(FIXTURE_DECLARATION) == 1 and raw.replace(FIXTURE_DECLARATION, b'') == prior),
                    f'Actual source/header differs beyond the excluded fixture declaration: {relative}')
        require(not re.search(rb'^\s*#\s*define\s+GESHER_BINDER_PEER_FIXTURE', raw, re.M),
                'Fixture macro unexpectedly enabled in helper source')
        closure[relative] = dict(producer_sha256=hashlib.sha256(prior).hexdigest(),
                                helper_sha256=hashlib.sha256(raw).hexdigest(),
                                excluded_fixture_declaration=(raw != prior and not intentional),
                                intentional_production_change=bool(intentional))
        for local, public in re.findall(r'^\s*#\s*include\s*(?:"([^"]+)"|<(gesher/[^>]+)>)', raw.decode(), re.M):
            include = (path.parent / local if local else source / 'compat/posix/include' / public).resolve()
            require(include.is_relative_to(source) and include.is_file(), 'Unresolved project header')
            pending.append(include)
    require(set(INTENTIONAL_DELTAS).issubset(closure), 'Intentional fix omitted from source proof')
    return dict(intentional_changes=INTENTIONAL_DELTAS, retained_source=PRODUCER['checkout'], helper_source=HELPER_SOURCE, source_header_sha256=closure,
                target_before_sha256=hashlib.sha256(before).hexdigest(), target_after_sha256=hashlib.sha256(after).hexdigest(),
                test_link_delta='native_network_policy_test: netapi32 for actual disposable-user kernel controls',
                wrapper_sha256=digest(ROOT / '.github/ci-diagnostics/filesystem-helper/CMakeLists.txt'))


def main():
    require(os.environ.get('GITHUB_ACTIONS') == 'true'
            and os.environ.get('GITHUB_REPOSITORY') == PRODUCER['repo']
            and os.environ.get('GITHUB_REPOSITORY_ID') == PRODUCER['repo_id']
            and os.environ.get('GITHUB_EVENT_NAME') == 'workflow_dispatch'
            and os.environ.get('GITHUB_REF', '').startswith('refs/heads/codex/ci-pr644-')
            and os.environ.get('GITHUB_WORKFLOW') == 'pr644-installer-component'
            and os.environ.get('GITHUB_JOB') == 'filesystem-helper', 'Wrong helper component context')
    context = receipts.context()
    receipts.check_run(context)
    require(not git(ROOT, 'status', '--porcelain', '--untracked-files=no'), 'Modified component sources')
    proof = source_proof(context)
    tag = '20261006'
    name = f'llvm-mingw-{tag}-ucrt-ubuntu-22.04-x86_64.tar.xz'
    release = receipts.get_json(f'repos/mstorsjo/llvm-mingw/releases/tags/{tag}')
    assets = [row for row in release['assets'] if row['name'] == name]
    require(release['tag_name'] == tag and len(assets) == 1, 'Compiler release missing or ambiguous')
    asset = assets[0]
    require(asset['browser_download_url'] == f'https://github.com/mstorsjo/llvm-mingw/releases/download/{tag}/{name}'
            and asset.get('digest') == 'sha256:' + LLVM_ARCHIVE_SHA256, 'Compiler archive differs from the reviewed SHA-256 identity')
    subprocess.run(['gh', 'release', 'download', tag, '--repo', 'mstorsjo/llvm-mingw', '--pattern', name], check=True)
    require(digest(ROOT / name) == asset['digest'][7:], 'Compiler archive digest mismatch')
    sdk = ROOT / 'helper-toolchain'
    sdk.mkdir()
    subprocess.run(['tar', '-xJf', name, '-C', str(sdk)], check=True)
    compiler_root = sdk / name.removesuffix('.tar.xz')
    build = ROOT / 'helper-build'
    subprocess.run(['cmake', '-G', 'Ninja', '-S', '.github/ci-diagnostics/filesystem-helper', '-B', str(build),
                    '-DCMAKE_TOOLCHAIN_FILE=' + str(ROOT / 'helper-source/cmake/toolchain-llvm-mingw.cmake'),
                    '-DGESHER_SOURCE=' + str(ROOT / 'helper-source'),
                    '-DLLVM_MINGW=' + str(compiler_root), '-DCMAKE_BUILD_TYPE=RelWithDebInfo',
                    '-DCMAKE_EXPORT_COMPILE_COMMANDS=ON'], check=True)
    subprocess.run(['cmake', '--build', str(build), '--target', *BUILD_TARGETS, '--verbose'], check=True)
    output = ROOT / 'helper-supplier'
    output.mkdir()
    executables = {}
    for target in BUILD_TARGETS:
        executable = build / (target + '.exe')
        require(executable.is_file(), 'Real CMake output fix did not produce root executable: ' + target)
        (output / executable.name).write_bytes(executable.read_bytes())
        executables[executable.name] = dict(sha256=digest(executable), size=executable.stat().st_size)
    commands = json.loads((build / 'compile_commands.json').read_text())
    commands = [entry for entry in commands if any(target + '.dir' in entry['command'] for target in BUILD_TARGETS)]
    require(len(commands) == 12, 'Expected twelve actual production source compilations')
    require(all('GESHER_BINDER_PEER_FIXTURE' not in entry['command'] for entry in commands),
            'Isolated fixture macro must remain absent in actual compilation')
    executable = build / 'gesher-filesystem-host.exe'
    evidence = dict(scope='real standalone filesystem helper and security tests; component only', context=context,
                    source_proof=proof, compiler_archive={key: asset[key] for key in ('id', 'name', 'digest', 'size', 'browser_download_url')},
                    compiler_version=subprocess.check_output([str(compiler_root / 'bin/x86_64-w64-mingw32-clang++'), '--version'], text=True),
                    compile_commands=commands, executables=executables, executable_sha256=digest(executable), executable_size=executable.stat().st_size)
    (output / 'filesystem-helper-provenance.json').write_text(json.dumps(evidence, indent=2) + '\n')
    receipts.check_run(context)
    receipts.check_checkout(context)
    print('FILESYSTEM_HELPER_COMPONENT ' + json.dumps(evidence, sort_keys=True), flush=True)


if __name__ == '__main__':
    main()
