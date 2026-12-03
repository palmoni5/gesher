"""Exact fixture-only update over an explicitly earlier native/Java diagnostic."""
from pathlib import Path
import subprocess
import runtime_startup as current
from runtime_startup import ROOT, digest, git, require, save
REF = '27750bc99d89d22c4af37289c4ae11804539a9cd'
EXPECTED = {'tests/windows/shell/UsbAuthorityInstaller.ps1': 'a3dc2c967b917df2650da8dc6947e1c968a825227fda0bd5ade7d9e531d46b57', 'tests/windows/shell/UsbAuthorityIdentityProbe.ps1': 'a9c4f546b49ed0577fede9a977bb524af50a2f98fcdaed8fb88737846a18c945'}
context = current.base()
source = ROOT / 'reinstall-fixture'
require(git(source, 'rev-parse', 'HEAD').decode().strip() == REF
        and not git(source, 'status', '--porcelain', '--untracked-files=no'), 'Wrong/modified reinstall fixture checkout')
for name, expected in EXPECTED.items():
    target = source / name
    require(target.is_file() and not target.is_symlink() and digest(target) == expected, 'Changed exact reinstall fixture bytes')
save('startup-reinstall-fixture.json', dict(consumer=context, source=REF, sha256=EXPECTED,
    scope='Current fixture scripts only; native/Java component identities remain separately recorded, not current whole-runtime qualification'))
