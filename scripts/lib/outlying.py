"""Verify the bounded federal-source review for the nine Minor Outlying Islands."""
import hashlib
import json
from pathlib import Path

REVIEW = Path('data/research/outlying/2026-12-19/authority-review.json')


def authority_reviews(root):
    review = json.loads((root / REVIEW).read_text())
    expected = {r['id'] for r in json.loads((root / 'data/national/outlying.json').read_text())}
    areas = review['areas']
    if len(areas) != 9 or len({r['id'] for r in areas}) != 9 or {r['id'] for r in areas} != expected:
        raise ValueError('Outlying review must account for all nine distinct frame entries')
    result = {}
    for row in areas:
        if row['exhaustive'] or row['independent_review'] != 'pending':
            raise ValueError('This bounded author review cannot establish exhaustive or independent review')
        manifest = json.loads((root / row['source_manifest']).read_text())
        sources = [r for r in manifest if r['id'] == row['source_id']]
        if len(sources) != 1:
            raise ValueError('Missing or ambiguous primary source: ' + row['id'])
        source = sources[0]
        if source['access_outcome'] not in ('retrieved_html', 'retrieved_pdf'):
            raise ValueError('Unretrieved outlying source: ' + row['id'])
        if any(row[key] != source[key] for key in ('url', 'text_sha256')) or row['source_sha256'] != source['sha256']:
            raise ValueError('Outlying source reference drift: ' + row['id'])
        blob = (root / source['text_path']).read_bytes()
        if hashlib.sha256(blob).hexdigest() != source['text_sha256']:
            raise ValueError('Outlying text hash mismatch: ' + row['id'])
        raw = root / source['raw_path']
        if raw.exists() and (hashlib.sha256(raw.read_bytes()).hexdigest() != source['sha256'] or raw.stat().st_size != source['bytes']):
            raise ValueError('Outlying original hash/size mismatch: ' + row['id'])
        if source['access_outcome'] == 'retrieved_html':
            if not source.get('reviewed_anchors') or any(q not in blob.decode() for q in source['reviewed_anchors']):
                raise ValueError('Outlying agency anchor missing: ' + row['id'])
        else:
            text = json.loads(blob)
            if source['source_edition'] != '32 CFR chapter VII, July 1, 2025 edition':
                raise ValueError('Wake annual edition changed; substantive rereview required')
            if '§ 935.152' not in text['pages'][14] or 'The erection of any structure or' not in text['pages'][14]:
                raise ValueError('Wake structure-permit passage missing')
        result[row['id']] = dict(row, reading_scope=source['reading_scope'],
                                source_capture_date=source['attempted_at'], review_file=str(REVIEW))
    return result
