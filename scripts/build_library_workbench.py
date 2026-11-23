"""Build traceable recipe choices, phase tips and ingredient affinities locally.

Existing human approvals are preserved. Recipe adoption is a personal choice,
not activation of a book as globally approved culinary or medical knowledge.
"""
import hashlib
import json

import yaml
from ingest_mcgee_keys import DEST, VAULT, note

# Title, source section, source anchor, ingredients, actions, checks, tags.
RECIPES = [
    ('מחית תפוחים וקינמון', 'SRC-SUE-QUINN-SUGAR-FREE-SEC-014', '1kg sweet apples',
     ['1000 גרם תפוחים מתוקים, ללא ליבה וחתוכים, עם הקליפה', '2 כפיות קינמון טחון — לא חובה'],
     ['חמם תנור ל־170°C. הנח את התפוחים בכלי מתאים לתנור וכסה.', 'אפה כשעה או עד שהתפוחים רכים לגמרי. ערבב באמצע האפייה.', 'העבר לבלנדר או למעבד מזון, הוסף קינמון אם בחרת בו וטחון עד לקבלת מחית חלקה. שמור בכלי אטום במקרר.'],
     ['הכלי מכוסה ומתאים לתנור.', 'התפוחים רכים לגמרי.', 'המחית חלקה.'], ['פרי', 'פרווה', 'ללא רכיב גלוטן מפורש']),
    ('כדורי משמש וקוקוס', 'SRC-SUE-QUINN-SUGAR-FREE-SEC-049', '120g rolled oats',
     ['120 גרם שיבולת שועל', '70 גרם חמאת בוטנים לא ממותקת', '100 גרם משמשים מיובשים מוכנים לאכילה', '40 גרם אורז תפוח', '20 גרם קוקוס טחון ועוד מעט לציפוי', '80–100 גרם מחית תפוחים לא ממותקת'],
     ['טחן את שיבולת השועל לאבקה במעבד מזון.', 'הוסף חמאת בוטנים, משמשים, אורז תפוח וקוקוס. טחן עד שהתערובת מתאחדת.', 'הוסף תחילה 80 גרם מחית תפוחים וטחון. הוסף עוד מהכמות שבמתכון רק אם צריך כדי שהמסה תתאחד.', 'גלגל כפיות גדושות לכדורים וצפה בקוקוס. שמור בכלי אטום במקרר.'],
     ['שיבולת השועל טחונה.', 'המרכיבים מפוזרים בתערובת.', 'המסה מתאחדת ואפשר ליצור ממנה כדורים.', 'הכדורים מצופים ושמורים במקרר.'], ['פרי', 'מכיל בוטנים', 'שיבולת שועל: לבדוק סימון ללא גלוטן']),
    ('מוס שוקולד ותמרים', 'SRC-SUE-QUINN-SUGAR-FREE-SEC-073', '200g pitted fresh dates',
     ['200 גרם תמרים טריים מגולענים', '400 מ״ל חלב קוקוס סמיך או קרם קוקוס', '50 גרם קקאו לא ממותק', '1 כפית תמצית וניל', '3 כפות שמן קוקוס מומס', '60 גרם פטל ועוד להגשה', 'קצפת להגשה — לא חובה'],
     ['טחן את התמרים במעבד מזון למחית.', 'הוסף את יתר מרכיבי המוס וטחון עד שהתערובת חלקה.', 'חלק לארבעה כלים אישיים, ישר את פני המוס וצנן במקרר לפחות 3 שעות עד להתייצבות.', 'הגש עם פטל; קצפת היא אפשרות הגשה מהמקור.'],
     ['התמרים נטחנים למחית.', 'התערובת חלקה.', 'המוס התייצב לאחר הקירור.', 'התוספות תואמות את העדפותיך.'], ['פרי', 'לבדוק תווית וניל וקצפת']),
    ('פודינג צ׳יה, בננה ופירות יער', 'SRC-SUE-QUINN-SUGAR-FREE-SEC-074', '80g chia seeds',
     ['500 מ״ל חלב שקדים או חלב', '2 בננות גדולות', '2 כפיות תמצית וניל', '80 גרם זרעי צ׳יה', '160 גרם פירות יער אדומים חתוכים'],
     ['טחן בבלנדר את החלב שבחרת, הבננות והווניל עד לתערובת חלקה.', 'העבר לקערה, ערבב פנימה את זרעי הצ׳יה, כסה וצנן במקרר למשך הלילה.', 'חלק לקערות, הוסף את פירות היער והגש מיד.'],
     ['בסיס הפרי חלק.', 'זרעי הצ׳יה מעורבבים בבסיס והקערה מכוסה במקרר.', 'פירות היער נוספו לפני ההגשה.'], ['פרי', 'לבחור סוג חלב ולבדוק אלרגנים']),
    ('גלידת פירות יער ותמרים', 'SRC-SUE-QUINN-SUGAR-FREE-SEC-081', '500g frozen mixed berries',
     ['500 גרם תערובת פירות יער קפואים', '80–120 גרם תמרים טריים מגולענים, לפי הטעם', '120 מ״ל קרם קוקוס או שמנת'],
     ['הנח את המרכיבים במעבד מזון וטחון עד למרקם חלק וקרמי.', 'הגש מיד. למרקם מוצק יותר, המקור מציע להעביר למקפיא ל־30 דקות.', 'אם שמרת במקפיא זמן ארוך יותר, טחן שוב עד למרקם קרמי לפני ההגשה.'],
     ['המרקם חלק וקרמי.', 'המרקם מתאים להגשה שבחרת.', 'הקינוח שוב קרמי לפני ההגשה.'], ['פרי', 'לבחור קרם ולבדוק תווית']),
    ('ארטיק תות ותמרים', 'SRC-SUE-QUINN-SUGAR-FREE-SEC-083', '500g strawberries',
     ['500 גרם תותים ללא העלים', '80 גרם תמרים טריים מגולענים', '100 מ״ל שמנת מתוקה סמיכה', 'כמה טיפות מי ורדים, לפי הטעם'],
     ['טחן את התותים והתמרים בבלנדר. הוסף שמנת ומי ורדים וטחון עד שהתערובת מתאחדת.', 'מזוג לתבניות ארטיקים והקפא 5–8 שעות, או עד שהתערובת קפואה.', 'העבר את התבניות בקצרה תחת מים חמימים כדי לשחרר את הארטיקים.'],
     ['התערובת אחידה.', 'הארטיקים קפואים לפני חילוץ.', 'הארטיקים משתחררים מהתבניות.'], ['פרי', 'חלבי']),
    ('רוטב לימון ושמן זית — נוסראט', 'PAGE-NOSRAT-295', 'Lemon Vinaigrette',
     ['1/2 כפית גרידת לימון דקה', '2 כפות מיץ לימון טרי', '1 1/2 כפיות חומץ יין לבן', '5 כפות שמן זית', '1 שן שום', 'קורט נדיב מלח', 'קורט פלפל שחור טחון'],
     ['מזוג לקערה קטנה או לצנצנת את גרידת הלימון, המיץ, החומץ ושמן הזית.', 'מעך את שן השום והוסף לרוטב. הוסף מלח ופלפל וערבב או נער.', 'טעם עם עלה חסה והתאם מלח וחומציות לפי הטעם.', 'הנח לפחות 10 דקות והוצא את שן השום לפני השימוש. כסה ושמור שאריות במקרר עד יומיים, לפי המקור.'],
     ['מרכיבי הרוטב בכלי.', 'המרכיבים מעורבבים.', 'הטעימה נעשתה יחד עם עלה חסה.', 'שן השום הוצאה לפני השימוש.'], ['ללא המתקה', 'פרווה']),
    ('רוטב בשמל בסיסי — לא ספר בישול', 'PAGE-AVIR-194', 'רוטב בשמל בסיסי',
     ['50 גרם חמאה', '50 גרם קמח', '500 גרם חלב חמים'],
     ['התך חמאה במחבת על אש קטנה עד בינונית. בדוק שאינה מתחילה להישרף.', 'הוסף קמח וערבב היטב עד שנוצרת משחה אחידה.', 'הזלף את החלב החמים בהדרגה תוך ערבוב. שמור על חימום שמעלה אדים ובעבוע קל, בלי רתיחה.', 'עצור כשהרוטב מכסה את גב הכף בשכבה דקה. השתמש מיד לפי המקור.'],
     ['החמאה מותכת ואינה שרופה.', 'הרביכה אחידה.', 'אין רתיחה והרוטב מתערבב באופן אחיד.', 'גב הכף מצופה בשכבה דקה.'], ['חלבי', 'מכיל קמח — אינו מתכון ללא גלוטן']),
]

ALIASES = {'mushrooms': 'פטריות', 'cremini mushrooms': 'פטריות קרמיני', 'chanterelles': 'שנטרל',
           'lentils': 'עדשים', 'walnuts': 'אגוזי מלך', 'white beans': 'שעועית לבנה',
           'cream': 'שמנת', 'parsley': 'פטרוזיליה', 'shallots': 'שאלוט', 'onions': 'בצל',
           'tomatoes': 'עגבניות', 'garlic': 'שום', 'lemon': 'לימון', 'basil': 'בזיליקום',
           'apples': 'תפוחים', 'apricots': 'משמשים', 'almonds': 'שקדים', 'chocolate': 'שוקולד',
           'cinnamon': 'קינמון', 'carrots': 'גזר', 'ginger': 'ג׳ינג׳ר', 'beets': 'סלק',
           'rice': 'אורז', 'potatoes': 'תפוחי אדמה', 'spinach': 'תרד', 'pears': 'אגסים',
           'strawberries': 'תותים', 'bananas': 'בננות', 'dates': 'תמרים'}


def read(path):
    raw = path.read_bytes()
    _, front, body = raw.decode('utf-8-sig').split('---', 2)
    return yaml.safe_load(front), body, hashlib.sha256(raw).hexdigest()


def build():
    nodes = {}
    for path in VAULT.rglob('*.md'):
        if '/_assets/' in path.as_posix():
            continue
        try:
            meta, body, digest = read(path)
        except (ValueError, UnicodeError, yaml.YAMLError):
            continue
        if isinstance(meta, dict) and 'id' in meta:
            nodes[meta['id']] = (meta, body, digest, path)
    recipes = []
    for number, (title, node_id, anchor, ingredients, actions, checks, tags) in enumerate(RECIPES, 1):
        meta, body, digest, path = nodes[node_id]
        if anchor not in body:
            raise ValueError(f'Missing source anchor for {title}')
        source = meta['sources'][0]
        recipe_id = f'book_recipe_{number:03}_{digest[:12]}'
        recipe = {'id': recipe_id, 'title': title, 'url': '', 'ingredients': ingredients,
                  'steps': [{'id': f'{recipe_id}_step_{i}', 'text': action,
                             'before_tip': 'עבוד לפי הכמויות והמרכיבים שבמתכון שבחרת.', 'after_check': check}
                            for i, (action, check) in enumerate(zip(actions, checks, strict=True), 1)],
                  'acquisition': 'local_book', 'source_sha256': digest,
                  'book_source': {'source_id': source['source_id'], 'node_id': node_id,
                                  'citation': source.get('citation', source['source_id']), 'source_node_sha256': digest},
                  'missing_details': ['ניסוח עברי מעובד מהמקור; בדוק את הרכיבים, החלופות והשלבים לפני צירוף למנה.'],
                  'review_status': 'USER_REFERENCE_NOT_VALIDATED'}
        recipes.append({'snapshot': recipe, 'source_path': path.relative_to(VAULT).as_posix(),
                        'tags': tags, 'scope': 'בחירה אישית למנה; לא אישור מאגר גורף'})
        note(DEST / 'Workbench' / f'{recipe_id}.md',
             {'id': recipe_id, 'type': 'RECIPE_REFERENCE', 'name': title, 'project_scope': 'chef_mind',
              'private_owner_id': 'owner', 'verification_status': 'PRELIMINARY', 'human_review_status': 'PENDING',
              'runtime_use': 'USER_SELECTED_RECIPE_ONLY', 'sources': [source]},
             f'# {title}\n\nמקור: [[{node_id}]].\n\n' + '\n'.join(f'- {x}' for x in ingredients)
             + '\n\n' + '\n\n'.join(f'{i}. {x}\n\nבדיקה: {c}' for i, (x, c) in enumerate(zip(actions, checks, strict=True), 1)) + '\n')
    native_path = DEST / 'supplied-native-recipes.json'
    if native_path.exists():
        native = json.loads(native_path.read_text(encoding='utf-8'))
        translated_nodes = {r['snapshot']['book_source']['node_id'] for r in recipes}
        recipes.extend(r for r in native['recipes']
                       if r['snapshot']['book_source']['node_id'] not in translated_nodes)
    tips = []
    active = json.loads((DEST / 'reviewed-manifest.json').read_text(encoding='utf-8'))['records']
    pending = json.loads((DEST / 'supplied-20261108-pending-manifest.json').read_text(encoding='utf-8'))['records']
    records = {r['id']: r for r in pending + active}
    for record in records.values():
        meta, body, digest, path = nodes[record['id']]
        if digest != record['sha256']:
            raise ValueError('Knowledge revision changed')
        approved = meta.get('human_review_status') == 'APPROVED'
        for phase, text in [('before', meta.get('chef_tip', meta.get('description', ''))),
                            ('after', ' · '.join(meta.get('checkpoints', [])))]:
            if text:
                tips.append({'id': record['id'] + ':' + phase, 'title': meta.get('name', record['id']),
                             'phase': phase, 'text': text, 'foods': meta.get('target_foods', []),
                             'keywords': meta.get('step_keywords', []), 'source_ids': [s['source_id'] for s in meta.get('sources', [])],
                             'node_id': record['id'], 'active': record in active,
                             'review_status': 'HUMAN_APPROVED' if approved else 'PENDING' if record in pending else 'SOURCE_CHECKED_LEGACY'})
    # Include earlier Food Lab / McGee material as source-linked reference tips,
    # without silently turning historical source checks into human approvals.
    known = {t['node_id'] for t in tips}
    for node_id, (meta, body, digest, path) in nodes.items():
        if node_id in known or not node_id.startswith(('EVD-FLB-', 'EVD-MCG-RNG-')):
            continue
        text = meta.get('chef_tip') or meta.get('description') or meta.get('claim')
        if not isinstance(text, str) or not text:
            continue
        tips.append({'id': node_id + ':reference', 'title': meta.get('name', node_id), 'phase': 'reference',
                     'text': text, 'foods': meta.get('target_foods', []) or meta.get('tags', []),
                     'keywords': [], 'source_ids': [s.get('source_id', '') for s in meta.get('sources', [])],
                     'node_id': node_id, 'active': False, 'review_status': 'REFERENCE_ONLY'})
    affinities = []
    for node_id, (meta, body, digest, path) in nodes.items():
        if not node_id.startswith('SRC-VEGETARIAN-FLAVOR-BIBLE-SEC-'):
            continue
        affinity_open = False
        for line in body.splitlines():
            line = line.strip()
            if line == 'Flavor Affinities':
                affinity_open = True
                continue
            if not line:
                continue
            if ' + ' not in line:
                affinity_open = False
                continue
            if not affinity_open or len(line) > 280 or len(line.split(' + ')) < 3:
                continue
            parts = [p.strip() for p in line.split(' + ')]
            if any(not p for p in parts):
                continue
            translated = [ALIASES.get(p.casefold(), p) for p in parts]
            affinities.append({'id': 'affinity_' + hashlib.sha256((node_id + line).encode()).hexdigest()[:20],
                               'text': ' + '.join(translated), 'original': line, 'ingredients': parts,
                               'search_terms': translated + parts, 'node_id': node_id,
                               'source_id': 'SRC-VEGETARIAN-FLAVOR-BIBLE', 'source_node_sha256': digest,
                               'review_status': 'SOURCE_PAIRING_NOT_A_RECIPE'})
    books = []
    ids = {r['snapshot']['book_source']['source_id'] for r in recipes}
    ids.update(s for t in tips for s in t['source_ids'])
    ids.update(['SRC-VEGETARIAN-FLAVOR-BIBLE', 'SRC-REESE-WHEAT-SUGAR-FREE', 'SRC-BAKED-PERFECTION-SUPPLIED', 'SRC-FOODLAB-2015', 'SRC-MCGEE-2004', 'SRC-MODCUIS-2011'])
    for source_id in sorted(ids):
        if source_id not in nodes:
            continue
        meta = nodes[source_id][0]
        books.append({'source_id': source_id, 'title': meta.get('name', source_id),
                      'recipes': sum(r['snapshot']['book_source']['source_id'] == source_id for r in recipes),
                      'tips': sum(source_id in t['source_ids'] for t in tips),
                      'affinities': sum(a['source_id'] == source_id for a in affinities),
                      'availability_note': {
                          'SRC-MODCUIS-2011': 'קיים רישום מקור בלבד; אין כאן עותק מלא שחולץ למתכונים.',
                          'SRC-BAKED-PERFECTION-SUPPLIED': 'הקובץ שסופק הוא פרסום בן ארבעה עמודים, לא הספר.',
                          'SRC-REESE-WHEAT-SUGAR-FREE': 'המקור נקלט; מתכונים עם דבש, אגבה וסוכר קוקוס דורשים סינון לפי העדפותיך.'
                      }.get(source_id, '')})
    payload = {'owner_id': 'owner', 'recipes': recipes, 'tips': tips, 'affinities': affinities, 'books': books}
    (DEST / 'library-workbench.json').write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf-8')
    note(DEST / 'Library-Workbench.md',
         {'id': 'LIBRARY-WORKBENCH', 'type': 'SOURCE_INDEX', 'name': 'מתכונים, טיפים וצירופי טעם מכל הספרים',
          'project_scope': 'chef_mind', 'private_owner_id': 'owner', 'verification_status': 'PRELIMINARY'},
         '# מתכונים, טיפים וצירופי טעם\n\n'
         f'{len(recipes)} מתכונים מעובדים לבחירה, {len(tips)} רשומות הסבר ובדיקה, '
         f'{len(affinities)} צירופי טעם מהמקור.\n\n'
         'כולל חומר קודם של נוסראט, לא ספר בישול, McGee ו־The Food Lab. סטטוס האישור נשמר בכל רשומה. '
         'מקור רשום ללא עותק מלא אינו מוצג כאילו חולץ במלואו.\n\n'
         + '\n'.join(f'- [[{r["snapshot"]["id"]}|{r["snapshot"]["title"]}]]' for r in recipes) + '\n')
    print(json.dumps({'recipes': len(recipes), 'tips': len(tips), 'affinities': len(affinities), 'books': len(books)}))


if __name__ == '__main__':
    build()
