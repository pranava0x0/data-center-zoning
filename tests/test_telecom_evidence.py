import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))

from lib import telecom_evidence as te  # noqa: E402


class CommittedText(unittest.TestCase):
    def test_no_publisher_page_or_pdf_is_committed(self):
        files = subprocess.run(['git', 'ls-files', 'data/telecom'], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split()
        self.assertEqual([f for f in files if f.endswith(('.html', '.htm', '.pdf'))], [])

    def test_no_google_api_key_in_committed_text(self):
        key = re.compile(r'AIza[0-9A-Za-z_-]{35}')
        self.assertEqual([p.name for p in te.TEXT.glob('*.json') if key.search(p.read_text())], [])

    def test_every_retrieved_source_replays_from_its_text(self):
        sources = json.loads((ROOT / 'data/telecom/sources.json').read_text())
        for k, s in sources.items():
            if s['status'] == 'retrieved':
                self.assertNotIn('path', s, k)
                self.assertTrue(te.load(s), k)

    def test_html_keeps_text_and_drops_page_code(self):
        body = b'<html><script>var key="AIza' + b'x' * 35 + b'";</script><p>Permit  required</p></html>'
        rec = te.extract('x', body, 'html')
        self.assertEqual(rec, dict(format='html', text='Permit required'))

    def test_changed_text_fails_the_receipt(self):
        s = dict(text_path='data/telecom/text/' + next(te.TEXT.glob('*.json')).name, text_sha256='0' * 64)
        with self.assertRaises(ValueError):
            te.load(s)


if __name__ == '__main__':
    unittest.main()
