"""Check every mandatory runtime entry, then add only the separately built helper."""
import json
from pathlib import Path
import re
import shutil

from installer_component import ROOT, require
from filesystem_helper import digest


def main():
    manifest = ROOT / 'tools/package/usb-broker-runtime-files.iss'
    roots = {'BuildDir': ROOT / 'dist', 'SourcePath': ROOT / 'tools/package',
             'FilesystemToolsDir': ROOT / 'component-suppliers/artifacts/filesystem_tools/filesystem-tools'}
    entries = []
    for number, line in enumerate(manifest.read_text().splitlines(), 1):
        if not line.startswith('#emit'):
            continue
        match = re.fullmatch(r'#emit EmitRuntimeFile\(AddBackslash\((BuildDir|SourcePath|FilesystemToolsDir)\) \+ "([^"]+)", "([^"]*)"\)', line)
        require(match is not None, f'Unknown mandatory runtime entry at line {number}')
        root, relative, _ = match.groups()
        require('..' not in relative.replace('\\', '/').split('/'), 'Unsafe mandatory runtime entry')
        path = roots[root] / Path(relative.replace('\\', '/'))
        require(not path.is_symlink(), 'Linked mandatory runtime file')
        entries.append(dict(line=number, root=root, path=relative, present_before_overlay=path.is_file()))
    missing = [(entry['root'], entry['path']) for entry in entries if not entry['present_before_overlay']]
    require(missing == [('BuildDir', 'gesher-filesystem-host.exe')],
            'Original verified runtime missing members differ from the one diagnosed gap: ' + repr(missing))
    ledger_path = ROOT / 'ci-owners.json'
    ledger = json.loads(ledger_path.read_text())
    require('gesher-filesystem-host.exe' not in ledger, 'Existing supplier owns the helper path')
    evidence = json.loads((ROOT / 'component-context.json').read_text())
    helper = ROOT / 'component-helper/gesher-filesystem-host.exe'
    require(digest(helper) == evidence['separately_built_helper']['provenance']['executable_sha256'],
            'Verified helper changed before assembly')
    target = roots['BuildDir'] / helper.name
    require(not target.exists(), 'Refusing to replace an original runtime member')
    shutil.copy2(helper, target)
    ledger[helper.name] = dict(path=helper.name, owner='separate_real_filesystem_helper_component')
    ledger_path.write_text(json.dumps(ledger, sort_keys=True))
    for entry in entries:
        path = roots[entry['root']] / Path(entry['path'].replace('\\', '/'))
        require(path.is_file() and not path.is_symlink(), 'Mandatory runtime file still missing')
        entry['present_after_overlay'] = True
        entry['sha256'] = digest(path)
    inventory = dict(scope='component only; older full producer plus real separately built missing helper',
                     original_missing=missing, required_entries=entries,
                     assembled_members=sorted(item.relative_to(roots['BuildDir']).as_posix()
                                              for item in roots['BuildDir'].rglob('*') if item.is_file()))
    (ROOT / 'runtime-inventory.json').write_text(json.dumps(inventory, indent=2) + '\n')
    print('COMPONENT_RUNTIME_INVENTORY ' + json.dumps(inventory, sort_keys=True), flush=True)


if __name__ == '__main__':
    main()
