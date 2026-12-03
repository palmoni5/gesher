#!/usr/bin/env python3
"""Exercise the production Binder role guard with real Windows child tokens."""
import argparse
from pathlib import Path
import subprocess
import tempfile
ROOT = Path(__file__).resolve().parents[1]
p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--cxx', default='cl')
a = p.parse_args()
with tempfile.TemporaryDirectory(prefix='binder-role-') as td:
    work = Path(td)
    exe = work / 'binder-role.exe'
    subprocess.run([a.cxx, '/nologo', '/std:c++20', '/EHsc', '/W4', '/WX', '/MT',
                    '/D_WIN32_WINNT=0x0A00', '/DNOMINMAX', '/I' + str(ROOT / 'compat/posix/include'),
                    str(ROOT / 'tests/native/binder_server_role_test.cc'), '/Fe:' + str(exe),
                    '/link', 'advapi32.lib', 'userenv.lib'], cwd=work, check=True, timeout=90)
    subprocess.run([str(exe)], cwd=work, check=True, timeout=45)
