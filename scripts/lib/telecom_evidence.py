"""Committed text of archived telecom sources.

The repository keeps what the collector reads, not the publisher's bytes: the extracted text of each page (PDF text
page by page), stored as data/telecom/text/<source id>.json. sources.json keeps the SHA-256 and size of the original
bytes as the provenance receipt and the SHA-256 of the committed text as the replay check. Original files stay in
the local evidence cache (cache/telecom/, not committed), so publishers' page code, including the browser API keys
some city sites embed, never enters the public repo.
"""
import hashlib
import io
import json
import re
from functools import lru_cache
from pathlib import Path
from lib.discovery import HTML

R = Path(__file__).resolve().parents[2]
TEXT = R / 'data/telecom/text'
RAW = R / 'cache/telecom'
FORMAT = {'application/pdf': 'pdf', 'text/html': 'html', 'application/json': 'json', 'text/plain': 'txt'}


def text(raw):
    parser = HTML()
    parser.feed(raw)
    return ' '.join(' '.join(parser.parts).split())


def parse_vdot(raw):
    """Fields and step timeline of a Virginia Permit Transparency application page."""
    fields = {text(k): text(v) for k, v in re.findall(r'<h6[^>]*>(.*?)</h6>\s*<p[^>]*>(.*?)</p>', raw, re.S)}
    applicant = re.search(r'Applicant Name</(?:h\d|label)>\s*<p[^>]*>(.*?)</p>', raw, re.S)
    if not applicant:
        # The header uses a div rather than p in some portal editions.
        fields['Applicant Name'] = text(raw).split('Applicant Name', 1)[1].split('On this page', 1)[0].strip()
    else:
        fields['Applicant Name'] = text(applicant[1])
    rows = []
    for block in re.findall(r'<tr[^>]*>(.*?)</tr>', raw, re.S):
        cells = [text(v) for v in re.findall(r'<td[^>]*>(.*?)</td>', block, re.S)]
        if len(cells) == 11:
            rows.append(dict(zip(['step', 'substep', 'description', 'target_start', 'target_end', 'actual_start', 'actual_end', 'assignee', 'target_duration', 'actual_duration', 'status'], cells)))
    return fields, rows


def extract(key, body, fmt):
    """The record the collector replays, from the original bytes."""
    if fmt == 'pdf':
        from pypdf import PdfReader
        return dict(format='pdf', pages=[p.extract_text() or '' for p in PdfReader(io.BytesIO(body)).pages])
    raw = body.decode('utf-8', errors='replace')
    if fmt == 'html':
        rec = dict(format='html', text=text(raw))
        if re.fullmatch(r'vdot-\d+', key):
            fields, timeline = parse_vdot(raw)
            rec.update(fields=fields, timeline=timeline)
        return rec
    return dict(format=fmt, text=raw)


def store(key, body, fmt):
    """Write the committed text record and the local raw copy; return the receipt fields for sources.json."""
    rec = extract(key, body, fmt)
    blob = (json.dumps(rec, ensure_ascii=False, indent=1) + '\n').encode()
    TEXT.mkdir(parents=True, exist_ok=True)
    (TEXT / f'{key}.json').write_bytes(blob)
    RAW.mkdir(parents=True, exist_ok=True)
    (RAW / f'{key}.{fmt}').write_bytes(body)
    return dict(text_path=str((TEXT / f'{key}.json').relative_to(R)), text_sha256=hashlib.sha256(blob).hexdigest(),
                sha256=hashlib.sha256(body).hexdigest(), bytes=len(body), format=fmt)


def load(source):
    """The committed text record, checked against its receipt."""
    return _load(source['text_path'], source['text_sha256'])


@lru_cache(maxsize=None)
def _load(rel, sha):
    blob = (R / rel).read_bytes()
    if hashlib.sha256(blob).hexdigest() != sha:
        raise ValueError('Committed source text changed: ' + rel)
    return json.loads(blob)


def page_text(source, page=None):
    """Whitespace-normalized text; for a PDF, one page (1-based) or the whole document."""
    rec = load(source)
    if rec['format'] == 'pdf':
        return ' '.join(' '.join(p.split()) for p in ([rec['pages'][page - 1]] if page else rec['pages']))
    return rec['text']


def lines(source):
    """PDF text with line breaks kept (the attachment tables are parsed line by line)."""
    return '\n'.join(load(source)['pages'])
