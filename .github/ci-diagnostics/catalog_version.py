"""Personal-fork CI only: replay an explicitly captured upstream release catalog.

This is not a production fallback for a failed API read. The fork's job token
cannot read the canonical repository; the maintainer captured its actual public
catalog with their existing authenticated gh session before dispatching CI.
Canonical release/version code and all catalog acceptance rules stay unchanged.
"""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/ci'))
from release_version import REPOSITORY, REPOSITORY_ID, build_version

CATALOG_SHA256 = '643d87ccf4b208bf91d068c9512745def8c93a9a7fce9a4c92a0727694209524'

if (os.environ.get('GITHUB_ACTIONS') != 'true'
        or os.environ.get('GITHUB_REPOSITORY') != 'palmoni5/gesher'
        or os.environ.get('GITHUB_EVENT_NAME') != 'workflow_dispatch'
        or not os.environ.get('GITHUB_REF', '').startswith('refs/heads/codex/ci-pr644-')):
    raise RuntimeError('This catalog snapshot is only for the personal-fork CI diagnostic')

raw = Path(__file__).with_name('canonical-catalog.json').read_bytes()
if hashlib.sha256(raw).hexdigest() != CATALOG_SHA256:
    raise RuntimeError('Captured catalog digest mismatch')
snapshot = json.loads(raw)
if (snapshot['repository'] != REPOSITORY or snapshot['repository_id'] != REPOSITORY_ID
        or snapshot['private'] is not False or snapshot['captured_by'] != 'palmoni5'
        or snapshot['method'] != 'authenticated maintainer gh api GET'
        or snapshot['endpoint'] != f'https://api.github.com/repos/{REPOSITORY}/releases'):
    raise RuntimeError('Captured catalog identity mismatch')
captured = datetime.fromisoformat(snapshot['captured_at'])
if captured.tzinfo is None or not 0 <= (datetime.now(timezone.utc) - captured).total_seconds() <= 86400:
    raise RuntimeError('Recapture the upstream catalog before another diagnostic run')
pages = snapshot['pages']
if (not isinstance(pages, list) or not 1 <= len(pages) <= 100
        or any(not isinstance(page, list) or len(page) != 100 for page in pages[:-1])
        or not isinstance(pages[-1], list) or len(pages[-1]) >= 100):
    raise RuntimeError('Captured catalog is incomplete')


def captured_read(endpoint):
    for index, page in enumerate(pages, 1):
        if endpoint == f'repos/{REPOSITORY}/releases?per_page=100&page={index}':
            return page
    raise RuntimeError('Version computation requested an uncaptured endpoint')


print(f'FORK_DIAGNOSTIC_CATALOG repository={REPOSITORY} id={REPOSITORY_ID} '
      f'captured_at={snapshot["captured_at"]} sha256={CATALOG_SHA256}', file=sys.stderr)
print(build_version(os.environ, captured_read))
