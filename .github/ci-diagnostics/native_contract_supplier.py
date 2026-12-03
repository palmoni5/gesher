"""Exact retained native supplier for isolated observations, never full CI qualification."""
import json
import os
from pathlib import Path
from installer_component import ROOT, receipts, require
from fresh_native_startup import FRESH, native_selection, NATIVE

consumer = receipts.context()
require(consumer['workflow'] == 'pr644-runtime-startup-diagnostic'
        and consumer['repo'] == 'palmoni5/gesher'
        and os.environ['GITHUB_JOB'] == 'native-contracts', 'Wrong diagnostic receiver')
receipts.check_run(consumer)
selected = native_selection()
receipts.download(selected[1], NATIVE)
again = native_selection()
require(receipts.supplier_identity(selected) == receipts.supplier_identity(again), 'Supplier changed')
receipts.check_run(consumer)
receipts.check_checkout(consumer)
receipts.receipt(FRESH, selected[1], selected[0])
(ROOT / 'native-contract-context.json').write_text(json.dumps(dict(
    scope='Retained native contract observations only; no current runtime qualification',
    consumer=consumer, producer=FRESH, supplier=receipts.supplier_identity(selected)), indent=2)+'\n')
