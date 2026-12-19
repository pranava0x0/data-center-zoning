"""Capture primary HTML pages in a research manifest, or verify saved captures offline.

Successful retrieval and extraction do not establish substantive support or completeness.
Raw originals are retained in the ignored cache; extracted text is committed with its hash.
"""
import argparse
from datetime import datetime, timezone
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import sys
from urllib.error import HTTPError

R = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(R / 'scripts'))
from lib import net


class PageText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.skip = 0
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag in ('script', 'style'):
            self.skip += 1

    def handle_endtag(self, tag):
        if tag in ('script', 'style'):
            self.skip = max(0, self.skip - 1)

    def handle_data(self, data):
        if not self.skip and data.strip():
            self.parts.append(' '.join(data.split()))


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manifest', type=Path)
    parser.add_argument('--fetch', action='store_true')
    args = parser.parse_args()
    records = json.loads(args.manifest.read_text())
    for row in records:
        if args.fetch and row.get('access_outcome') != 'retrieved_html':
            row['attempted_at'] = datetime.now(timezone.utc).isoformat()
            try:
                try:
                    response = net.request(row['url'], timeout=45, retries=1)
                except (net.Refused, OSError) as first:
                    if isinstance(first, HTTPError):
                        raise
                    try:
                        response = net.request(row['url'], timeout=45, retries=1, transport='curl')
                    except Exception:
                        raise first
                raw = R / row['raw_path']
                raw.parent.mkdir(parents=True, exist_ok=True)
                raw.write_bytes(response.body)
                row.update(sha256=sha(response.body), bytes=len(response.body), final_url=response.url)
                page = PageText()
                page.feed(response.text)
                text = '\n'.join(page.parts) + '\n'
                for expected in row.get('required_text', []):
                    if expected.casefold() not in text.casefold():
                        raise ValueError('Expected page identity text missing: ' + expected)
                blob = text.encode()
                target = R / row['text_path']
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(blob)
                row.update(access_outcome='retrieved_html', text_sha256=sha(blob),
                           extractor='stdlib HTMLParser; scripts/styles omitted; text nodes separated by newlines',
                           reading_scope='Awaiting substantive review')
            except Exception as error:
                row.update(access_outcome='capture_or_extraction_failed', error=type(error).__name__ + ': ' + str(error)[:300])
            args.manifest.write_text(json.dumps(records, ensure_ascii=False, indent=2) + '\n')
        if row.get('access_outcome') == 'retrieved_html':
            text = (R / row['text_path']).read_bytes()
            if sha(text) != row['text_sha256']:
                raise ValueError('Text hash mismatch: ' + row['id'])
            raw = R / row['raw_path']
            if raw.exists() and (sha(raw.read_bytes()) != row['sha256'] or raw.stat().st_size != row['bytes']):
                raise ValueError('Original hash/size mismatch: ' + row['id'])
            decoded = text.decode()
            for quote in row.get('reviewed_anchors', []):
                if quote not in decoded:
                    raise ValueError('Reviewed anchor missing: ' + row['id'])
        print(row['id'], row.get('access_outcome', 'not_attempted'), flush=True)


if __name__ == '__main__':
    main()
