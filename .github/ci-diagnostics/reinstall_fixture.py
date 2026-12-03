"""Exact fixture-only update over an explicitly earlier native/Java diagnostic."""
from pathlib import Path
import subprocess
import runtime_startup as current
from runtime_startup import ROOT, digest, git, require, save
REF = '25ddf389f40e8247ed8b7ddba411762d5bf01856'
EXPECTED = {'tests/windows/shell/UsbAuthorityInstaller.ps1': 'c2a1633b78fbaca5864b56323e2c7e9462d08acde84dc8f62be1b814a05fbfcb', 'tests/windows/shell/UsbAuthorityIdentityProbe.ps1': 'a9c4f546b49ed0577fede9a977bb524af50a2f98fcdaed8fb88737846a18c945'}
context = current.base()
source = ROOT / 'reinstall-fixture'
require(git(source, 'rev-parse', 'HEAD').decode().strip() == REF
        and not git(source, 'status', '--porcelain', '--untracked-files=no'), 'Wrong/modified reinstall fixture checkout')
for name, expected in EXPECTED.items():
    target = source / name
    require(target.is_file() and not target.is_symlink() and digest(target) == expected, 'Changed exact reinstall fixture bytes')
save('startup-reinstall-fixture.json', dict(consumer=context, source=REF, sha256=EXPECTED,
    scope='Current fixture scripts only; native/Java component identities remain separately recorded, not current whole-runtime qualification'))
