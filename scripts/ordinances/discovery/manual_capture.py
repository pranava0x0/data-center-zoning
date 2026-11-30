"""Register a page a person saved by hand, for publishers that refuse automated retrieval.

    python3 scripts/ordinances/discovery/manual_capture.py URL FILE --method "browser save as HTML" --by "initials"

The file is hashed and stored in the evidence cache exactly like a fetched source, so the build's passage check,
review pins and change detection treat it the same way. The index entry records that it was captured by hand,
how, by whom and when. The build copies the capture method onto each rule that cites the source (``capture_method``:
``manual: <method>`` here, ``HTTP response`` for an automated fetch), so the card and the public exports show it. Who
saved the page stays in the source index and fetch history, which are not published. A capture never replaces a newer
automated fetch silently: an existing entry with different bytes is kept as ``previous_sha256``.

A capture is evidence of what the page said when saved. It does not show that the page is the edition in force.
"""
import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))  # scripts/ on the import path
import argparse, json, mimetypes
import lib.discovery as c

METHODS = ('browser save as HTML', 'browser print to PDF', 'publisher PDF download', 'publisher DOCX download')


def capture(url, path, method, by, mime=None):
    if method not in METHODS:
        raise SystemExit('Method must be one of: ' + '; '.join(METHODS))
    if not by.strip():
        raise SystemExit('Record who captured the file (--by)')
    b = pathlib.Path(path).read_bytes()
    if len(b) > c.LIMIT:
        raise SystemExit('File exceeds the source byte limit')
    key = c.address(url)
    mime = mime or mimetypes.guess_type(path)[0] or 'text/html'
    kind, text, links = c.parse(b, mime, key)
    if kind in ('unsupported',) or not text.strip() and kind != 'scan_needs_review':
        raise SystemExit('No readable text in the capture; save the page as HTML or PDF')
    h = c.digest(b)
    c.CACHE.mkdir(parents=True, exist_ok=True)
    (c.CACHE / (h + '.bin')).write_bytes(b)
    (c.CACHE / (h + '.txt')).write_text(text)
    c.dump(c.CACHE / (h + '.links.json'), links)
    index = c.read(c.INDEX, {})
    old = index.get(key, {})
    rec = dict(url=key, resolved=key, fetched_at=c.now(), sha256=h, text_sha256=c.digest(text.encode()), bytes=len(b), adapter=kind,
               capture_method='manual: ' + method, captured_by=by.strip())
    if old.get('sha256') and old['sha256'] != h:
        rec['previous_sha256'] = old['sha256']
    index[key] = rec
    c.dump(c.INDEX, index)
    with (c.OUT / 'fetch_history.jsonl').open('a') as f:
        f.write(json.dumps(rec) + '\n')
    return rec


if __name__ == '__main__':
    a = argparse.ArgumentParser()
    a.add_argument('url')
    a.add_argument('file')
    a.add_argument('--method', required=True, choices=METHODS)
    a.add_argument('--by', required=True)
    a.add_argument('--mime')
    x = a.parse_args()
    print(capture(x.url, x.file, x.method, x.by, x.mime))
