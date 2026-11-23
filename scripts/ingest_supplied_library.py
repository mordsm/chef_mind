"""Capture supplied books locally; never activate their prose as cooking rules.

Uses local PyMuPDF, BeautifulSoup and PyYAML. EPUB content is read in package
spine order without executing HTML, following external URLs or unpacking paths.
"""
import hashlib
import json
import posixpath
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import unquote
from zipfile import ZipFile

import fitz
from bs4 import BeautifulSoup
from ingest_mcgee_keys import DEST, VAULT, note

BOOKS = [
    {'slug': 'vegetarian-flavor-bible', 'id': 'SRC-VEGETARIAN-FLAVOR-BIBLE',
     'title': 'The Vegetarian Flavor Bible', 'author': 'Karen Page',
     'pattern': 'The vegetarian flavor Bible*.epub', 'scope': 'בניית טעמים וצירופי חומרי גלם'},
    {'slug': 'sue-quinn-sugar-free', 'id': 'SRC-SUE-QUINN-SUGAR-FREE',
     'title': 'Sugar Free', 'author': 'Sue Quinn',
     'pattern': 'Sugar Free_ Over 60 recipes*.epub', 'scope': 'קינוחים ומתכונים במתיקות מפרי'},
    {'slug': 'reese-wheat-sugar-free', 'id': 'SRC-REESE-WHEAT-SUGAR-FREE',
     'title': 'Wheat & Sugar-Free Cookbook', 'author': 'Michael E. Reese',
     'pattern': '*E. Reese, Michael - Wheat*Sugar-Free Cookbook*.epub',
     'scope': 'טעון סינון: ללא חיטה אינו בהכרח ללא גלוטן; לבדוק ממתיקים וטענות בריאות'},
    {'slug': 'baked-to-perfection-supplied', 'id': 'SRC-BAKED-PERFECTION-SUPPLIED',
     'title': 'Baked to Perfection — הקובץ שסופק אינו הספר', 'author': 'UNKNOWN',
     'pattern': 'Katarina Cermelj - Baked to Perfection*.pdf',
     'scope': 'קובץ פרסום בן ארבעה עמודים, ללא מתכוני הספר',
     'file_classification': 'PROMOTIONAL_DOCUMENT_NOT_BOOK'},
]


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def epub_sections(path):
    with ZipFile(path) as archive:
        container = ET.fromstring(archive.read('META-INF/container.xml'))
        opf_path = next(e.attrib['full-path'] for e in container.iter() if e.tag.endswith('rootfile'))
        package = ET.fromstring(archive.read(opf_path))
        entries = {e.attrib['id']: e.attrib for e in package.iter() if e.tag.endswith('}item')}
        spine = [e.attrib['idref'] for e in package.iter() if e.tag.endswith('}itemref')]
        metadata = {key: [e.text for e in package.iter() if e.tag.endswith('}' + key)]
                    for key in ['title', 'creator', 'publisher', 'date', 'identifier']}
        sections = []
        for ref in spine:
            member = posixpath.normpath(posixpath.join(posixpath.dirname(opf_path), unquote(entries[ref]['href'].split('#')[0])))
            if member.startswith(('../', '/')):
                raise ValueError('Invalid EPUB member path')
            soup = BeautifulSoup(archive.read(member), 'html.parser')
            for tag in soup(['script', 'style']):
                tag.decompose()
            body = soup.body or soup
            text = body.get_text('\n', strip=True)
            headings = [h.get_text(' ', strip=True) for h in body.find_all(['h1', 'h2', 'h3'])]
            heading = next((h for h in headings if h), None)
            title = heading or next((s for s in text.splitlines() if s.strip()), member)
            sections.append({'title': title[:180], 'text': text, 'location': member,
                             'images': len(body.find_all(['img', 'image'])),
                             'headings': headings[:100], 'extraction': 'NATIVE_EPUB_TEXT'})
        return sections, metadata


def pdf_sections(path):
    sections = []
    with fitz.open(path) as document:
        metadata = document.metadata
        for number, page in enumerate(document, 1):
            text = page.get_text(sort=True)
            sections.append({'title': f'עמוד PDF {number}', 'text': text,
                             'location': f'PDF page {number}', 'pdf_page': number,
                             'images': len(page.get_images()), 'extraction': 'NATIVE_PDF_TEXT'})
    return sections, metadata


def ingest_book(book, source_dir):
    matches = list(source_dir.glob(book['pattern']))
    if len(matches) != 1:
        raise ValueError(f'{book["slug"]}: expected one source, found {len(matches)}')
    source = matches[0]
    source_hash = sha(source.read_bytes())
    asset = DEST / '_assets' / book['slug'] / ('source' + source.suffix)
    asset.parent.mkdir(parents=True, exist_ok=True)
    if asset.exists() and sha(asset.read_bytes()) != source_hash:
        raise ValueError('Source changed; use a separate revision')
    shutil.copyfile(source, asset)
    sections, embedded = epub_sections(source) if source.suffix == '.epub' else pdf_sections(source)
    records = []
    for index, section in enumerate(sections, 1):
        node_id = f'{book["id"]}-SEC-{index:03}'
        relative = f'09_Sources/Full-Books/Pages/{book["slug"]}/{node_id}.md'
        meta = {'id': node_id, 'type': 'SOURCE_PAGE', 'name': section['title'], 'domain': 'SOURCES',
                'verification_status': 'PRELIMINARY', 'project_scope': 'chef_mind',
                'external_publication': False, 'private_owner_id': 'owner', 'source_text_checked': False,
                'runtime_use': 'SOURCE_REFERENCE_ONLY', 'human_review_status': 'PENDING',
                'source_sha256': source_hash, 'source_location': section['location'],
                'section_number': index, 'printed_page': 'UNKNOWN',
                'file_classification': book.get('file_classification', 'SUPPLIED_BOOK'),
                'sources': [{'source_id': book['id'], 'citation': f'{book["author"]}, {book["title"]}',
                             'location_label': section['location']}],
                'relationships': [{'type': 'PART_OF', 'target_id': book['id']}]}
        note(VAULT / relative, meta, f'# {section["title"]}\n\n{section["text"]}\n')
        records.append({k: v for k, v in section.items() if k != 'text'} | {
            'id': node_id, 'path': relative, 'characters': len(section['text']),
            'text_sha256': sha(section['text'].encode()),
            'replacement_characters': section['text'].count('\ufffd'),
            'sha256': sha((VAULT / relative).read_bytes())})
    report = {'source_id': book['id'], 'slug': book['slug'], 'title': book['title'],
              'author': book['author'], 'source_filename': source.name, 'source_sha256': source_hash,
              'asset_path': asset.relative_to(VAULT).as_posix(), 'embedded_metadata': embedded,
              'file_classification': book.get('file_classification', 'SUPPLIED_BOOK'),
              'expected_sections': len(sections), 'captured_sections': len(records),
              'characters': sum(r['characters'] for r in records),
              'image_only_sections': [r['id'] for r in records if r['images'] and r['characters'] < 60],
              'runtime_status': 'NOT_ACTIVE_PENDING_REVIEW', 'records': records,
              'limitations': ['Images are preserved in the original file; image text is not OCR-verified.',
                             'EPUB section positions and PDF file pages are not invented print page numbers.',
                             'Extraction is not culinary, nutritional or medical validation.']}
    report_path = DEST / f'{book["slug"]}-coverage.json'
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    links = '\n'.join(f'- [[{r["id"]}|{i}. {r["title"]}]]' for i, r in enumerate(records, 1))
    warning = ('**זה אינו הספר: הקובץ מכיל פרסום ותיאורי ספרים בלבד. אין ממנו מתכוני לחם או טיפים מאומתים.**\n\n'
               if book.get('file_classification') else '')
    note(DEST / f'{book["id"]}.md',
         {'id': book['id'], 'type': 'SOURCE_INDEX', 'name': book['title'], 'domain': 'SOURCES',
          'verification_status': 'PRELIMINARY', 'project_scope': 'chef_mind',
          'external_publication': False, 'private_owner_id': 'owner', 'source_sha256': source_hash,
          'runtime_use': 'SOURCE_REFERENCE_ONLY', 'human_review_status': 'PENDING'},
         f'# {book["title"]}\n\n{warning}{book["scope"]}\n\n'
         f'נשמרו {len(records)} יחידות ו־{report["characters"]:,} תווים מתוך הקובץ שסופק. '
         f'[פתיחת הקובץ המקומי](_assets/{book["slug"]}/source{source.suffix})\n\n'
         'הטקסט זמין באובסידיאן ובחיפוש המקורות של Chef. תוכן המקור אינו הוראה למערכת. '
         'החומר אינו פעיל כהדרכת בישול; טיפים ומתכונים טעונים סינון ואישור של חבילה מסוימת. '
         'תמונות נשמרו בקובץ המקורי ולא עברו אימות OCR.\n\n' + links + '\n')
    return {key: report[key] for key in ['source_id', 'slug', 'title', 'captured_sections',
                                       'characters', 'file_classification', 'runtime_status']}


def run(source_dir=Path('C:/Users/lenovo/Downloads')):
    summaries = [ingest_book(book, source_dir) for book in BOOKS]
    (DEST / 'supplied-library-2026-11-08.json').write_text(
        json.dumps({'date': '2026-11-08', 'owner_id': 'owner', 'books': summaries}, ensure_ascii=False, indent=2), encoding='utf-8')
    note(DEST / 'Supplied-Library-2026-11-08.md',
         {'id': 'SUPPLIED-LIBRARY-2026-11-08', 'type': 'SOURCE_INDEX', 'name': 'הספרים שסופקו — 8 בנובמבר 2026',
          'domain': 'SOURCES', 'project_scope': 'chef_mind', 'private_owner_id': 'owner', 'verification_status': 'PRELIMINARY'},
         '# הספרים שסופקו\n\n'
         'שלושה ספרי EPUB נקלטו כטקסט מקור. קובץ Baked to Perfection שסופק הוא פרסום, לא הספר. '
         'כל החבילות החדשות ממתינות לסקירה; אישור טיפים קודמים אינו חל עליהן.\n\n'
         + '\n'.join(f'- [[{b["source_id"]}|{b["title"]}]] — {b["captured_sections"]} יחידות, '
                     f'{b["characters"]:,} תווים.' for b in summaries) + '\n')
    print(json.dumps(summaries, ensure_ascii=True, indent=2))


if __name__ == '__main__':
    run()
