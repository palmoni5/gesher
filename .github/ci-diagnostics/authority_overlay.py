"""Explicit authority/core-Binder (audio excluded) overlay; never whole-current-runtime evidence."""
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
ledger = (ROOT / 'retained-owners.json').read_bytes()
overlays = {}
for name in ('gesher-usb-authority.exe', 'binderd.exe'):
    target, source = ROOT / 'dist' / name, ROOT / 'runtime-component' / name
    require(target.is_file() and not target.is_symlink() and source.is_file() and not source.is_symlink(), 'Linked or missing component')
    before = dict(sha256=digest(target), size=target.stat().st_size)
    require(before == base['native_files'][name], 'Assembled base component changed')
    after = proof['executables'][name]
    require(after == dict(sha256=digest(source), size=source.stat().st_size), 'Current component changed')
    shutil.copy2(source, target)
    require(after == dict(sha256=digest(target), size=target.stat().st_size), 'Overlay bytes changed')
    overlays[name] = dict(base=before, current=after)
require((ROOT / 'retained-owners.json').read_bytes() == ledger, 'Overlay changed ledger')
require(current.verify_current_files(context) == proof and native.revalidate(context) == base, 'Suppliers changed during overlay')
save('startup-authority-overlay.json', dict(
    scope='Explicit current authority and core Binder WITHOUT production audio augmentation; no complete Binder or whole-runtime qualification; other native and Java/boot retain separate identities',
    consumer=context, base_native=base['native_context'], overlays=overlays,
    component_identity=identity, component_provenance=proof,
    authority_source_delta_sha256=native.AUTHORITY_DELTA, broker_source_delta_sha256=native.BROKER_DELTA))
