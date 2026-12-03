"""Exact fixture-only update over an explicitly earlier native/Java diagnostic."""
from pathlib import Path
import subprocess
import runtime_startup as current
from runtime_startup import ROOT, digest, git, require, save
REF = '9e93c4c8bb197979dcbd1437425ce9a8c63a59a5'
EXPECTED = {'tests/windows/shell/UsbAuthorityInstaller.ps1': '1fbd174b8ee50caa6b175cc26f1410896f73d58e404184f8cba670bd9d914467', 'tests/windows/shell/UsbAuthorityIdentityProbe.ps1': '3ee621ab453a92a22a478b59d9549577a560902392042b31001dd3046763efad'}
context = current.base()
source = ROOT / 'reinstall-fixture'
require(git(source, 'rev-parse', 'HEAD').decode().strip() == REF
        and not git(source, 'status', '--porcelain', '--untracked-files=no'), 'Wrong/modified reinstall fixture checkout')
for name, expected in EXPECTED.items():
    target = source / name
    require(target.is_file() and not target.is_symlink() and digest(target) == expected, 'Changed exact reinstall fixture bytes')
save('startup-reinstall-fixture.json', dict(consumer=context, source=REF, sha256=EXPECTED,
    scope='Current fixture scripts only; native/Java component identities remain separately recorded, not current whole-runtime qualification'))
