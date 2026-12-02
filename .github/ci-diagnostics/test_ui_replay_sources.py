"""Real Linux symlink regression for the isolated fork UI source inventory."""
import hashlib
import os
from pathlib import Path
import sys
import tempfile
import unittest
import ui_replay


class SourceLinks(unittest.TestCase):
    def sources(self, root):
        source = root / 'source'
        target = root / 'copy'
        file = source / 'core/java/p/Change.java'
        file.parent.mkdir(parents=True)
        file.write_text('package p; class Change { @ChangeId static final long FLAG = 123L; }')
        provider = source / 'location/lib/java/p/Provider.java'
        provider.parent.mkdir(parents=True)
        provider.write_text('package p; class Provider {}')
        return source, target, {'p/Change.java'}

    def test_unused_external_header_and_directory_are_recorded_without_reading(self):
        with tempfile.TemporaryDirectory() as temporary:
            source, target, known = self.sources(Path(temporary))
            header = source / 'native/android/include/android/multinetwork.h'
            header.parent.mkdir(parents=True)
            lexical = '../../../../../../frameworks/native/missing.h'
            header.symlink_to(lexical)
            (source / 'unused-dir').symlink_to('../missing-directory', target_is_directory=True)
            result = ui_replay.copy_source_inputs(source, target, known)
            link = result['source_links']['native/android/include/android/multinetwork.h']
            self.assertEqual(link['target'], lexical)
            self.assertEqual(link['target_sha256'], hashlib.sha256(os.fsencode(lexical)).hexdigest())
            self.assertIn('excluded', link['disposition'])
            self.assertFalse((target / 'native/android/include/android/multinetwork.h').exists())
            self.assertEqual((target / 'location/lib/java/p/Provider.java').read_bytes(),
                             (source / 'location/lib/java/p/Provider.java').read_bytes())
            self.assertEqual(len(result['files']), 1)

    def test_required_external_java_and_location_root_fail_closed(self):
        for name in ('core/java/p/External.java', 'location/java'):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as temporary:
                source, target, known = self.sources(Path(temporary))
                link = source / name
                link.parent.mkdir(parents=True, exist_ok=True)
                link.symlink_to('../missing-unpinned-project')
                with self.assertRaisesRegex(RuntimeError, 'needs a pinned dependency'):
                    ui_replay.copy_source_inputs(source, target, known)
                self.assertFalse((target / name).exists())

    def test_required_internal_java_uses_only_real_pinned_bytes(self):
        with tempfile.TemporaryDirectory() as temporary:
            source, target, known = self.sources(Path(temporary))
            real = source / 'real-input.txt'
            real.write_text('package p; class Actual {}')
            link = source / 'core/java/p/Actual.java'
            link.symlink_to(os.path.relpath(real, link.parent))
            result = ui_replay.copy_source_inputs(source, target, known)
            self.assertEqual((target / 'core/java/p/Actual.java').read_bytes(), real.read_bytes())
            self.assertFalse((target / 'core/java/p/Actual.java').is_symlink())
            self.assertIn('same pinned project', result['source_links']['core/java/p/Actual.java']['disposition'])


if __name__ == '__main__':
    if sys.platform != 'linux':
        raise SystemExit('This regression requires actual Linux symlinks; run in the Linux component job')
    unittest.main()
