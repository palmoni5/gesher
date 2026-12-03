"""Exact pinned native supplier for isolated observations, never full CI qualification."""
import json
import os
from installer_component import ROOT, receipts, require
PRODUCER = dict(repo='palmoni5/gesher', repo_id='1478198422', head_repo='1478198422',
    run_id='47142218285', attempt='1', head='ce33eb1e4d17269b1de2e5613c2cb85e5d056a9b', checkout='ce33eb1e4d17269b1de2e5613c2cb85e5d056a9b', workflow='ci')
SPECS = [dict(name='windows-x64', producer='build', destination='windows_x64')]
consumer = receipts.context()
require(consumer['workflow'] == 'pr644-runtime-startup-diagnostic'
        and consumer['repo'] == 'palmoni5/gesher'
        and os.environ['GITHUB_JOB'] == 'native-contracts', 'Wrong diagnostic receiver')
receipts.check_run(consumer)
selected = receipts.batch_snapshot(PRODUCER, SPECS)['windows-x64']
require(selected[0]['id'] == 144380782634, 'Wrong pinned successful native job')
receipts.download(selected[1], ROOT / 'native-contract-supplier')
again = receipts.batch_snapshot(PRODUCER, SPECS, revalidate=True)['windows-x64']
require(receipts.supplier_identity(selected) == receipts.supplier_identity(again), 'Supplier changed')
receipts.check_run(consumer)
receipts.check_checkout(consumer)
receipts.receipt(PRODUCER, selected[1], selected[0])
(ROOT / 'native-contract-context.json').write_text(json.dumps(dict(
    scope='Pinned native contract observations only; no complete runtime qualification',
    consumer=consumer, producer=PRODUCER, supplier=receipts.supplier_identity(selected)), indent=2)+'\n')
