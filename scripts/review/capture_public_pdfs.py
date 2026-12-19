"""Capture a manifest of primary-source PDFs; verify saved texts by default.

python3 scripts/review/capture_public_pdfs.py manifest.json --fetch
Research-only extraction dependency: PyMuPDF==1.26.4. Site builds use committed text, without it.
Retrieval honors lib.net robots/spacing/refusal rules. Extraction is not substantive source review.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys
from urllib.error import HTTPError

R = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(R / 'scripts'))
from lib import net


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manifest', type=Path)
    parser.add_argument('--fetch', action='store_true')
    args = parser.parse_args()
    records = json.loads(args.manifest.read_text())
    for row in records:
        if row.get('access_outcome') != 'retrieved_pdf' and args.fetch:
            row['attempted_at'] = datetime.now(timezone.utc).isoformat()
            try:
                try:
                    body = net.get(row['url'], timeout=45, retries=1)
                except (net.Refused, OSError) as first:
                    if isinstance(first, HTTPError):
                        raise
                    try:
                        body = net.get(row['url'], timeout=45, retries=1, transport='curl')
                    except Exception:
                        raise first
                raw = R / row['raw_path']
                raw.parent.mkdir(parents=True, exist_ok=True)
                raw.write_bytes(body)  # preserve the original before attempting extraction
                row.update(sha256=sha(body), bytes=len(body), access_outcome='captured_pending_extraction')
                import pymupdf
                with pymupdf.open(stream=body, filetype='pdf') as doc:
                    rec = dict(format='pdf', pages=[page.get_text('text') for page in doc])
                blob = (json.dumps(rec, ensure_ascii=False, indent=1) + '\n').encode()
                text_path = R / row['text_path']
                text_path.parent.mkdir(parents=True, exist_ok=True)
                text_path.write_bytes(blob)
                row.update(access_outcome='retrieved_pdf', text_sha256=sha(blob), pages=len(rec['pages']),
                           extractor='PyMuPDF ' + pymupdf.VersionBind,
                           reading_scope='Awaiting substantive review; successful extraction is not a claim-support verdict.')
            except Exception as error:
                row['access_outcome'] = 'capture_or_extraction_failed'
                row['error'] = type(error).__name__ + ': ' + str(error)[:300]
            args.manifest.write_text(json.dumps(records, ensure_ascii=False, indent=2) + '\n')
        if row.get('access_outcome') == 'retrieved_pdf':
            blob = (R / row['text_path']).read_bytes()
            if sha(blob) != row['text_sha256']:
                raise ValueError('Text hash mismatch: ' + row['id'])
            raw = R / row['raw_path']
            if raw.exists() and (sha(raw.read_bytes()) != row['sha256'] or raw.stat().st_size != row['bytes']):
                raise ValueError('Original hash/size mismatch: ' + row['id'])
        print(row['id'], row.get('access_outcome', 'not_attempted'), row.get('pages', ''), flush=True)


if __name__ == '__main__':
    main()
