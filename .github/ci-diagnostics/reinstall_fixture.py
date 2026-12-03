"""Exact fixture-only update over an explicitly earlier native/Java diagnostic."""
from pathlib import Path
import subprocess
import runtime_startup as current
from runtime_startup import ROOT, digest, git, require, save
REF = '170cfef0abf9d203a052cbfd8ff74f58d6c6b83b'
EXPECTED = {'tests/windows/shell/UsbAuthorityInstaller.ps1': '38d6d233c2a14714980cd2dbaff81cb0fedb607c3059763df956ede00a061711', 'tests/windows/shell/UsbAuthorityIdentityProbe.ps1': 'a9c4f546b49ed0577fede9a977bb524af50a2f98fcdaed8fb88737846a18c945'}
context = current.base()
source = ROOT / 'reinstall-fixture'
require(git(source, 'rev-parse', 'HEAD').decode().strip() == REF
        and not git(source, 'status', '--porcelain', '--untracked-files=no'), 'Wrong/modified reinstall fixture checkout')
for name, expected in EXPECTED.items():
    target = source / name
    require(target.is_file() and not target.is_symlink() and digest(target) == expected, 'Changed exact reinstall fixture bytes')
save('startup-reinstall-fixture.json', dict(consumer=context, source=REF, sha256=EXPECTED,
    scope='Current fixture scripts only; native/Java component identities remain separately recorded, not current whole-runtime qualification'))
