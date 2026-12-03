"""Exact pinned native supplier for isolated observations, never full CI qualification."""
import json
import os
from installer_component import ROOT, receipts, require
PRODUCER = dict(repo='palmoni5/gesher', repo_id='1478198422', head_repo='1478198422',
    run_id='47159788414', attempt='1', head='b73fd1f81a5eff1d8a4179fd655676575dc08c17', checkout='b73fd1f81a5eff1d8a4179fd655676575dc08c17', workflow='ci')
SPECS = [dict(name='windows-x64', producer='build', destination='windows_x64')]
consumer = receipts.context()
require(consumer['workflow'] == 'pr644-runtime-startup-diagnostic'
        and consumer['repo'] == 'palmoni5/gesher'
        and os.environ['GITHUB_JOB'] == 'native-contracts', 'Wrong diagnostic receiver')
receipts.check_run(consumer)
selected = receipts.batch_snapshot(PRODUCER, SPECS)['windows-x64']
require(selected[0]['id'] == 144443909258, 'Wrong pinned successful native job')
receipts.download(selected[1], ROOT / 'native-contract-supplier')
again = receipts.batch_snapshot(PRODUCER, SPECS, revalidate=True)['windows-x64']
require(receipts.supplier_identity(selected) == receipts.supplier_identity(again), 'Supplier changed')
receipts.check_run(consumer)
receipts.check_checkout(consumer)
receipts.receipt(PRODUCER, selected[1], selected[0])
(ROOT / 'native-contract-context.json').write_text(json.dumps(dict(
    scope='Pinned native contract observations only; no complete runtime qualification',
    consumer=consumer, producer=PRODUCER, supplier=receipts.supplier_identity(selected)), indent=2)+'\n')
