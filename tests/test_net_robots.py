import io
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import lib.net as net  # noqa: E402


class Robots(unittest.TestCase):
    def test_byte_order_mark_does_not_hide_a_disallow(self):
        # app.leg.wa.gov serves robots.txt with a UTF-8 BOM before "User-agent: *"; it must still disallow everything.
        body = b'\xef\xbb\xbfUser-agent: *\r\nDisallow: /'
        net._robots.clear()
        with mock.patch.object(net, 'urlopen', return_value=io.BytesIO(body)) as op:
            op.return_value.__enter__ = lambda s: s
            op.return_value.__exit__ = lambda s, *a: None
            with self.assertRaises(net.Refused):
                net.polite('https://bom.example.gov/page')
        net._robots.clear()


if __name__ == '__main__':
    unittest.main()
