"""The bundle writer must produce archives accepted by its own restore implementation."""
import contextlib
import io
import os
from pathlib import Path
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch

R = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(R/'scripts'))
from pipeline import cache_bundle


class EvidenceBundle(unittest.TestCase):
    def test_nested_backup_is_rejected_before_inventory_or_overwrite(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            cache=root/'cache'
            backups=cache/'backups'
            backups.mkdir(parents=True)
            existing=backups/'earlier.tar'
            existing.write_bytes(b'earlier backup')
            alias=root/'alias'
            alias.symlink_to(backups,target_is_directory=True)
            with patch.multiple(cache_bundle,ROOT=root,CACHE=cache,INV=cache/'INVENTORY.tsv'):
                for dest in (cache,backups,alias):
                    with self.subTest(dest=dest),self.assertRaisesRegex(ValueError,'outside the source cache'):
                        cache_bundle.pack(dest)
                self.assertFalse((cache/'INVENTORY.tsv').exists())
                self.assertEqual(existing.read_bytes(),b'earlier backup')

    def test_hardlinked_evidence_roundtrips_as_regular_files(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            cache = root/'cache'
            cache.mkdir()
            original = cache/'first.bin'
            original.write_bytes(b'Pinned original bytes\x00\xff')
            os.link(original, cache/'second.bin')
            for prefix in ('chrome-test-', 'uat-parts-'):
                transient = cache/(prefix+'live')
                transient.mkdir()
                (transient/'changing.json').write_text('{}')
            with patch.multiple(cache_bundle,ROOT=root,CACHE=cache,INV=cache/'INVENTORY.tsv'), contextlib.redirect_stdout(io.StringIO()):
                cache_bundle.pack(root/'bundles')
                bundle = next((root/'bundles').glob('*.tar'))
                with tarfile.open(bundle) as archive:
                    self.assertTrue(archive.getmember('first.bin').isfile())
                    self.assertTrue(archive.getmember('second.bin').isfile())
                    self.assertEqual(set(archive.getnames()), {'INVENTORY.tsv','first.bin','second.bin'})
                fresh = root/'fresh'
                fresh.mkdir()
                with patch.multiple(cache_bundle,CACHE=fresh,INV=fresh/'INVENTORY.tsv'):
                    with self.assertRaises(SystemExit) as result:
                        cache_bundle.restore(bundle)
                    self.assertEqual(result.exception.code,0)
                self.assertEqual((fresh/'first.bin').read_bytes(),original.read_bytes())
                self.assertEqual((fresh/'second.bin').read_bytes(),original.read_bytes())
