"""Approve the owner-requested batch and extract source-native cookbook recipes."""
import hashlib
import json
import re
from datetime import UTC, datetime
from zipfile import ZipFile

import yaml
from bs4 import BeautifulSoup
from ingest_mcgee_keys import DEST, VAULT, note


def clean(tag):
    return ' '.join(tag.get_text(' ', strip=True).split())


def approve():
    approval_path = DEST / 'supplied-20261108-approval.json'
    if approval_path.exists():
        return
    pending_path = DEST / 'supplied-20261108-pending-manifest.json'
    pending = json.loads(pending_path.read_text(encoding='utf-8'))
    originals = []
    for record in pending['records']:
        path = VAULT / record['path']
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != record['sha256']:
            raise ValueError('Source-checked tip changed: ' + record['id'])
        _, front, body = raw.decode('utf-8').split('---', 2)
        meta = yaml.safe_load(front)
        if meta['human_review_status'] != 'PENDING' or not meta.get('source_text_checked'):
            raise ValueError('Unexpected tip status')
        originals.append((record, path, meta, body))
    timestamp = datetime.now(UTC).isoformat()
    records = []
    for record, path, meta, body in originals:
        meta.update(human_review_status='APPROVED', human_approved_at=timestamp,
                    human_approval_reference=approval_path.name, human_approval_scope='EXPLANATION_ONLY')
        body = body.replace('ממתין לאישור; אינו פעיל בבישול.', 'אושר במפורש על ידי בעל המערכת לשימוש כהסבר מותאם למנה.')
        note(path, meta, body.lstrip())
        records.append({**record, 'reviewed_sha256': record['sha256'],
                        'sha256': hashlib.sha256(path.read_bytes()).hexdigest()})
    manifest_path = DEST / 'reviewed-manifest.json'
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    ids = {r['id'] for r in records}
    manifest['records'] = [r for r in manifest['records'] if r['id'] not in ids] + records
    approval = {'status': 'APPROVED', 'approved_by': 'human_owner', 'approved_at': timestamp,
                'approval_channel': 'explicit_user_message_in_chat',
                'approval_text': 'וודא שכל הספרים האחרונים הוכנסו , אשר את כל הטיפים שלהם והכבנס את המתכונים שלהם כמו של בקודמים למאגר',
                'scope': 'ALL_10_PREPARED_SOURCE_CHECKED_EXPLANATORY_TIPS', 'records': records}
    approval_path.write_text(json.dumps(approval, ensure_ascii=False, indent=2), encoding='utf-8')
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
    pending.update(status='APPROVED', records=records, approval_reference=approval_path.name)
    pending_path.write_text(json.dumps(pending, ensure_ascii=False, indent=2), encoding='utf-8')
    review = DEST / 'Supplied-20261108-Review.md'
    text = review.read_text(encoding='utf-8').replace('human_review_status: PENDING', 'human_review_status: APPROVED')
    text = text.replace('הן אינן פעילות וממתינות לאישור מפורש.', 'כולן אושרו במפורש על ידי בעל המערכת ופעילות כהסברים מותאמים למנה.')
    review.write_text(text, encoding='utf-8')


def extract():
    recipes, coverage = [], []
    for slug in ['sue-quinn-sugar-free', 'reese-wheat-sugar-free']:
        report = json.loads((DEST / f'{slug}-coverage.json').read_text(encoding='utf-8'))
        asset = VAULT / report['asset_path']
        if hashlib.sha256(asset.read_bytes()).hexdigest() != report['source_sha256']:
            raise ValueError('Original book changed')
        count = 0
        with ZipFile(asset) as archive:
            for section in report['records']:
                path = VAULT / section['path']
                digest = hashlib.sha256(path.read_bytes()).hexdigest()
                if digest != section['sha256']:
                    raise ValueError('Extracted source changed')
                soup = BeautifulSoup(archive.read(section['location']), 'html.parser')
                found = []
                if slug.startswith('sue-'):
                    marker = next((h for h in soup.find_all('h2') if clean(h) == 'YOU NEED'), None)
                    if marker:
                        ingredients, actions = [], []
                        for p in marker.find_all_next('p'):
                            text = clean(p)
                            if not text or 'page' in p.get('class', []):
                                continue
                            if 'hang' in p.get('class', []):
                                ingredients.extend(x.strip() for x in text.split('•') if x.strip())
                            else:
                                actions.append(text)
                        found.append((clean(soup.find('h1')), ingredients, actions))
                elif 5 <= int(section['id'].rsplit('-', 1)[1]) <= 14:
                    markers = [p for p in soup.find_all('p') if clean(p) == 'Ingredients:']
                    for marker in markers:
                        title = clean(marker.find_previous('b'))
                        ingredients, actions = [], []
                        phase = 'ingredients'
                        for tag in marker.next_elements:
                            if getattr(tag, 'name', None) == 'p' and clean(tag) == 'Ingredients:':
                                break
                            if getattr(tag, 'name', None) == 'p' and clean(tag) == 'Instructions:':
                                phase = 'actions'
                            if getattr(tag, 'name', None) == 'p' and phase == 'ingredients' and clean(tag).startswith('For '):
                                ingredients.append(clean(tag))
                            if getattr(tag, 'name', None) == 'li':
                                own = BeautifulSoup(str(tag), 'html.parser').find('li')
                                for nested in own.find_all(['ol', 'ul']):
                                    nested.decompose()
                                if clean(own):
                                    (ingredients if phase == 'ingredients' else actions).append(clean(own))
                        found.append((title, ingredients, actions))
                for index, (title, ingredients, actions) in enumerate(found, 1):
                    if not title or not ingredients or not actions:
                        raise ValueError(f'Incomplete extraction: {section["id"]} {title}')
                    # Preserve original paragraph boundaries; never invent quantities or instructions.
                    chunks = []
                    for action in actions:
                        if len(action) <= 1000:
                            chunks.append(action)
                        else:
                            sentences = re.split(r'(?<=[.!?])\s+', action)
                            for sentence in sentences:
                                if chunks and len(chunks[-1]) + len(sentence) < 995:
                                    chunks[-1] += ' ' + sentence
                                else:
                                    chunks.append(sentence)
                    if len(chunks) > 30 or max(map(len, chunks)) > 1000 or len(ingredients) > 100:
                        raise ValueError('Recipe exceeds application limits: ' + title)
                    recipe_id = f'book_native_{section["id"]}_{index:02}'
                    matches = sorted(set(re.findall(r'\b(?:honey|agave|sugar|syrup|stevia|erythritol|xylitol|sucralose|sweetener)\b',
                                                    ' '.join(ingredients).lower())))
                    # Ingredient mentions of "unsweetened" / "sugar-free" still need a label check;
                    # report matches without claiming a medical or dietary certification.
                    tags = ['שפת מקור: אנגלית', 'מתכון מקורי מהספר']
                    if matches:
                        tags.append('בדיקת העדפת המתקה: ' + ', '.join(matches))
                    snapshot = {'id': recipe_id, 'title': title, 'url': '', 'ingredients': ingredients,
                                'steps': [{'id': f'{recipe_id}_step_{i}', 'text': text} for i, text in enumerate(chunks, 1)],
                                'acquisition': 'local_book', 'source_sha256': digest,
                                'book_source': {'source_id': report['source_id'], 'node_id': section['id'],
                                                'citation': report['title'] + ' — ' + section['location'],
                                                'source_node_sha256': digest},
                                'missing_details': ['טקסט המקור באנגלית; לא הושלמו פרטים שאינם כתובים במקור.'],
                                'review_status': 'USER_REFERENCE_NOT_VALIDATED'}
                    recipes.append({'snapshot': snapshot, 'source_path': section['path'], 'tags': tags,
                                    'scope': 'מתכון מקור לבחירה אישית', 'sweetener_mentions': matches})
                    note(DEST / 'Workbench' / f'{recipe_id}.md',
                         {'id': recipe_id, 'type': 'RECIPE_REFERENCE', 'name': title, 'private_owner_id': 'owner',
                          'project_scope': 'chef_mind', 'runtime_use': 'USER_SELECTED_RECIPE_ONLY',
                          'sources': [{'source_id': report['source_id'], 'source_node_id': section['id'],
                                       'source_sha256': report['source_sha256'], 'location_label': section['location']}]},
                         f'# {title}\n\nמקור: [[{section["id"]}]].\n\n' + '\n'.join('- ' + x for x in ingredients)
                         + '\n\n' + '\n\n'.join(f'{i}. {x}' for i, x in enumerate(chunks, 1)) + '\n')
                count += len(found)
        coverage.append({'source_id': report['source_id'], 'recipes': count, 'source_sha256': report['source_sha256']})
    payload = {'owner_id': 'owner', 'recipes': recipes, 'coverage': coverage}
    (DEST / 'supplied-native-recipes.json').write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(coverage))


if __name__ == '__main__':
    extract()
    approve()
