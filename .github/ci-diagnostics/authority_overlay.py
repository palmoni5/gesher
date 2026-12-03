"""Explicit one-authority diagnostic overlay; never whole-current-runtime evidence."""
import shutil
import runtime_startup as current
import fresh_native_startup as native
from runtime_startup import ROOT, ARTIFACT, digest, receipts, require, save

context = current.base()
require(__import__('os').environ['GITHUB_JOB'] == 'runtime', 'Wrong overlay receiver')
base = native.revalidate(context)
specs = [dict(name=ARTIFACT, producer='build-components')]
selected = current.select(context, specs)[ARTIFACT]
receipts.download(selected[1], ROOT / 'runtime-component')
proof = current.verify_current_files(context)
identity = list(receipts.supplier_identity(selected))
require(identity == list(receipts.supplier_identity(current.select(context, specs)[ARTIFACT])), 'Component supplier changed')
receipts.receipt(context, selected[1], selected[0])
target = ROOT / 'dist/gesher-usb-authority.exe'
source = ROOT / 'runtime-component/gesher-usb-authority.exe'
require(target.is_file() and not target.is_symlink() and source.is_file() and not source.is_symlink(), 'Linked or missing authority')
before = dict(sha256=digest(target), size=target.stat().st_size)
require(before == base['native_files'][target.name], 'Assembled base authority changed')
after = proof['executables'][source.name]
require(after == dict(sha256=digest(source), size=source.stat().st_size), 'Current authority changed')
ledger = (ROOT / 'retained-owners.json').read_bytes()
shutil.copy2(source, target)
require((ROOT / 'retained-owners.json').read_bytes() == ledger and after == dict(sha256=digest(target), size=target.stat().st_size), 'Overlay changed ledger or bytes')
require(current.verify_current_files(context) == proof and native.revalidate(context) == base, 'Suppliers changed during overlay')
save('startup-authority-overlay.json', dict(
    scope='One explicitly current authority; full base native and old Java/boot retain separate identities, not current whole-runtime qualification',
    consumer=context, base_native=base['native_context'], base_authority=before,
    current_authority=after, component_identity=identity, component_provenance=proof,
    source_delta_sha256=native.AUTHORITY_DELTA))
