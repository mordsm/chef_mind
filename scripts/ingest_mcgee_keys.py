"""Capture a supplied DRM-free AZW3's extracted EPUB locally, in spine order.

Run mobi.extract separately and pass the original and EPUB paths. Source text
is inert evidence, never interpreted as agent instructions or safety thresholds.
"""
import argparse
import hashlib
import json
import posixpath
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import ZipFile

import yaml
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
VAULT = ROOT / 'vault/Culinary-Knowledge'
DEST = VAULT / '09_Sources/Full-Books'
SOURCE_ID = 'SRC-MCGEE-KEYS-2010'


def digest(data):
    return hashlib.sha256(data).hexdigest()


def note(path, meta, body):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('---\n' + yaml.safe_dump(meta, allow_unicode=True, sort_keys=False)
                    + '---\n\n' + body, encoding='utf-8')


def ingest(original, epub):
    assets = DEST / '_assets/mcgee-keys'
    assets.mkdir(parents=True, exist_ok=True)
    for source, name in [(original, 'source.azw3'), (epub, 'source.epub')]:
        target = assets / name
        if target.exists() and digest(target.read_bytes()) != digest(source.read_bytes()):
            raise ValueError('Existing source differs; create a separate revision')
        shutil.copyfile(source, target)
    source_hash = digest(original.read_bytes())
    records = []
    with ZipFile(epub) as archive:
        container = ET.fromstring(archive.read('META-INF/container.xml'))
        opf_path = next(e.attrib['full-path'] for e in container.iter() if e.tag.endswith('rootfile'))
        opf = ET.fromstring(archive.read(opf_path))
        entries = {e.attrib['id']: e.attrib for e in opf.iter() if e.tag.endswith('}item')}
        spine = [e.attrib['idref'] for e in opf.iter() if e.tag.endswith('}itemref')]
        for index, ref in enumerate(spine, 1):
            item = entries[ref]
            member = posixpath.normpath(posixpath.join(posixpath.dirname(opf_path), item['href']))
            raw = archive.read(member)
            soup = BeautifulSoup(raw, 'html.parser')
            for tag in soup(['script', 'style']):
                tag.decompose()
            body = soup.body or soup
            # This edition stores most prose in divs, not paragraphs. Capture
            # every text node exactly once, including captions and table cells.
            text = body.get_text('\n', strip=True)
            headings = body.select('.fmht')
            heading = body.find(['h1', 'h2', 'h3', 'h4'])
            title = (' '.join(h.get_text(' ', strip=True) for h in headings)
                     if headings else heading.get_text(' ', strip=True) if heading
                     else next((line for line in text.splitlines() if line.strip()), member))
            title = title[:180]
            node_id = f'BOOK-MCGEE-KEYS-SEC-{index:03}'
            relative = f'09_Sources/Full-Books/Keys-2010/{node_id}.md'
            meta = {'id': node_id, 'type': 'SOURCE_PAGE', 'name': title,
                    'domain': 'SOURCES', 'verification_status': 'PRELIMINARY',
                    'project_scope': 'chef_mind', 'external_publication': False,
                    'runtime_use': 'SOURCE_REFERENCE_ONLY', 'source_text_checked': False,
                    'source_sha256': source_hash, 'epub_member': member,
                    'spine_position': index, 'printed_page': 'UNKNOWN',
                    'sources': [{'source_id': SOURCE_ID,
                                 'citation': f'Harold McGee, Keys to Good Cooking (2010), EPUB section {index}',
                                 'epub_member': member}],
                    'relationships': [{'type': 'PART_OF', 'target_id': SOURCE_ID}]}
            note(VAULT / relative, meta, f'# {title}\n\n{text}\n')
            records.append({'id': node_id, 'path': relative, 'title': title,
                            'epub_member': member, 'text_sha256': digest(text.encode()),
                            'characters': len(text), 'replacement_characters': text.count('\ufffd'),
                            'sha256': digest((VAULT / relative).read_bytes())})
    report = {'source_id': SOURCE_ID, 'source_sha256': source_hash,
              'sections': records, 'spine_sections': len(spine),
              'captured_sections': len(records), 'printed_page_numbers': 'UNKNOWN',
              'source_type': 'USER_SUPPLIED_LOCAL_BOOK', 'external_publication': False,
              'status': 'CAPTURED_NOT_BLANKET_APPROVED',
              'limitations': ['EPUB locations are used; no invented print pages.',
                             'Images remain in EPUB; their contents are not OCR-verified.',
                             'Source capture does not authorize every claim as cooking advice.']}
    (DEST / 'mcgee-keys-coverage.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    links = '\n'.join(f"- [[{r['id']}|{i}. {r['title']}]]" for i, r in enumerate(records, 1))
    note(DEST / f'{SOURCE_ID}.md',
         {'id': SOURCE_ID, 'type': 'SOURCE_INDEX', 'name': 'Keys to Good Cooking — Harold McGee (2010)',
          'domain': 'SOURCES', 'verification_status': 'PRELIMINARY', 'project_scope': 'chef_mind',
          'external_publication': False, 'source_sha256': source_hash},
         '# Keys to Good Cooking — מפת הספר\n\n'
         f'נקלטו {len(records)} יחידות בסדר הקריאה של הספר. זהו טקסט מקור מקומי מלא שחולץ, ולא תקציר.\n\n'
         '[עותק AZW3 מקומי](_assets/mcgee-keys/source.azw3) · [עותק EPUB מקומי](_assets/mcgee-keys/source.epub)\n\n'
         'המיקום מצוין לפי יחידת EPUB; מספרי עמודי דפוס אינם ידועים. תמונות נשמרו ב־EPUB ולא עברו אימות טקסט. '
         'המקור זמין לעיון ולחיפוש; רק טיפים שעובדו ונבדקו בנפרד יופעלו כהסברים במערכת.\n\n' + links + '\n')
    print(json.dumps({'sections': len(records), 'characters': sum(r['characters'] for r in records),
                      'source_sha256': source_hash}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('original', type=Path)
    parser.add_argument('epub', type=Path)
    args = parser.parse_args()
    ingest(args.original, args.epub)
