"""No overlay: retain every byte of the full current native supplier."""
import runtime_startup as current
import fresh_native_startup as native
from runtime_startup import ROOT, require, save

context = current.base()
require(__import__('os').environ['GITHUB_JOB'] == 'runtime', 'Wrong native observation receiver')
before = (ROOT / 'retained-owners.json').read_bytes()
native.verify_assembly(context)
require((ROOT / 'retained-owners.json').read_bytes() == before, 'Native verification changed ownership')
save('startup-authority-overlay.json', dict(
    scope='NO executable overlay: complete current native supplier; retained Java/boot remain separately identified and are not whole-current-runtime qualification',
    consumer=context, native_context=native.FRESH, component_replacements=[],
    current_product_source=current.CURRENT))
