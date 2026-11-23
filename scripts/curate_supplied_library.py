"""Prepare private, source-anchored suggestions for review, without activation."""
import hashlib
import json

from ingest_mcgee_keys import DEST, VAULT, note

NOTES = [
    ('vegetarian-flavor-bible', 61, 'cremini mushrooms + lentils + walnuts', 'פטריות, עדשים ואגוזי מלך',
     'הספר מציע את השילוב פטריות קרמיני, עדשים ואגוזי מלך ככיוון טעם. אפשר לבחון אותו בתכנון מנה; הכמויות ושיטת ההכנה דורשות מתכון מתאים.', ['פטריות קרמיני', 'עדשים'], ['תכנון', 'תיבול', 'ערבוב']),
    ('vegetarian-flavor-bible', 61, 'cremini mushrooms + walnuts + white beans', 'פטריות, שעועית לבנה ואגוזי מלך',
     'הספר מונה פטריות קרמיני, אגוזי מלך ושעועית לבנה כצירוף טעמים. לפני שילוב בדוק התאמה למנה ואלרגיה לאגוזים; זהו כיוון לפיתוח מנה ולא הוראת בישול מלאה.', ['פטריות קרמיני', 'שעועית לבנה'], ['תכנון', 'תיבול']),
    ('vegetarian-flavor-bible', 61, 'chanterelles + cream + parsley + shallots', 'פטריות שנטרל, שמנת, פטרוזיליה ושאלוט',
     'לרוטב חלבי עם פטריות שנטרל, הספר מציע צירוף של שמנת, פטרוזיליה ושאלוט. יש לבדוק שהמנה מיועדת להכנה חלבית ושכל המרכיבים זמינים.', ['שנטרל', 'chanterelles'], ['רוטב', 'תיבול', 'תכנון']),
    ('sue-quinn-sugar-free', 8, 'UNSWEETENED APPLE SAUCE', 'מחית תפוחים משנה גם את לחות הבלילה',
     'מחית תפוחים לא ממותקת יכולה לספק מתיקות ולחות. היא משנה את מאזן הנוזלים בבלילה, ולכן אין להחליף סוכר באותו משקל בלי מתכון שנבדק לכך.', ['מחית תפוחים', 'רסק תפוחים'], ['בלילה', 'אפייה', 'ערבוב']),
    ('sue-quinn-sugar-free', 8, 'soak in water before blitzing', 'ריכוך פירות יבשים לפני הכנת מחית',
     'כשמכינים מחית מפירות יבשים לפי מתכון מתאים, הספר מציע להשרות אותם במים לפני הטחינה. כמות מי ההשריה שנכנסת למתכון משפיעה על המרקם; אין יחס אחיד לכל קינוח.', ['תמרים', 'פירות יבשים'], ['השריה', 'טחינה', 'מחית']),
    ('sue-quinn-sugar-free', 8, 'Riper bananas', 'בננה בשלה ומתיקות בבלילה',
     'הספר מציע בננה מעוכה למאפים צפופים כמו עוגת גזר ולחם בננה, ומציין שבננות בשלות יותר מתוקות יותר. בננה מוסיפה גם לחות ומבנה, ולכן יש לעבוד לפי מתכון שמתאים לה.', ['בננה', 'עוגת גזר'], ['מעיכה', 'בלילה', 'אפייה']),
    ('sue-quinn-sugar-free', 8, 'some brands of vanilla extract contain added sugar', 'בדיקת תווית של וניל',
     'לפני הוספת תמצית וניל לקינוח המומתֵק בפרי, בדוק ברשימת המרכיבים אם נוספו סוכר או ממתיקים. הספר מציע וניל לא ממותק להוספת ארומה.', ['וניל', 'קינוח'], ['תיבול', 'הכנה', 'ערבוב']),
    ('sue-quinn-sugar-free', 73, 'Blitz the dates', 'מוס שוקולד המבוסס על תמרים',
     'בספר מופיע מוס שוקולד שבו טוחנים תמרים למחית, משלבים את יתר מרכיבי המוס ומקררים להתייצבות. זו מועמדות שמתאימה לכיוון של מתיקות מפרי; יש לבדוק את כל המרכיבים במתכון המקורי לפני אימוץ.', ['מוס שוקולד', 'תמרים'], ['טחינה', 'מוס', 'קירור']),
    ('sue-quinn-sugar-free', 74, 'stir in the chia seeds', 'שילוב זרעי צ׳יה לאחר טחינת בסיס הפרי',
     'בפודינג הצ׳יה שבספר טוחנים תחילה את החלב, הבננות והווניל, ורק אז מערבבים פנימה את זרעי הצ׳יה ומקררים. כך נשמרת הבחנה בין טחינת בסיס הפרי לבין ערבוב הזרעים.', ['פודינג ציה', 'פודינג צ׳יה', 'בננה'], ['טחינה', 'ערבוב', 'קירור']),
    ('sue-quinn-sugar-free', 81, 'blitz until smooth and', 'גלידת פירות יער במתיקות תמרים',
     'הספר כולל קינוח שבו טוחנים פירות יער קפואים, תמרים וקרם למרקם חלק. סוג הקרם משנה את ההרכב וההתאמה לאלרגיות; אין לסווג את הקינוח כנטול סוכרים.', ['פירות יער', 'גלידת פירות'], ['טחינה', 'הגשה', 'הקפאה']),
]


def build():
    if (DEST / 'supplied-20261108-approval.json').exists():
        raise ValueError('Approved batch must not be overwritten; create a new review batch')
    records = []
    readable = []
    for index, (slug, section, anchor, title, tip, foods, words) in enumerate(NOTES, 1):
        coverage = json.loads((DEST / f'{slug}-coverage.json').read_text(encoding='utf-8'))
        source = coverage['records'][section - 1]
        raw = (VAULT / source['path']).read_text(encoding='utf-8').split('---', 2)[2]
        if ' '.join(anchor.split()) not in ' '.join(raw.split()):
            raise ValueError(f'Missing anchor: {title}')
        node_id = f'EVD-SUPPLIED-20261108-{index:03}'
        path = DEST / 'Pending' / f'{node_id}.md'
        meta = {'id': node_id, 'type': 'EVIDENCE_RECORD', 'name': title, 'domain': 'SOURCES',
                'project_scope': 'chef_mind', 'private_owner_id': 'owner', 'external_publication': False,
                'verification_status': 'PRELIMINARY', 'source_text_checked': True,
                'human_review_status': 'PENDING', 'runtime_use': 'EXPLANATION_ONLY',
                'claim_type': 'INTERPRETATION', 'chef_tip': tip, 'description': tip,
                'target_foods': foods, 'step_keywords': words, 'conditions': {'method_id': ''},
                'sources': [{'source_id': coverage['source_id'], 'citation': f'{coverage["author"]}, {coverage["title"]}',
                             'location_label': f'יחידת EPUB {section}: {source["location"]}',
                             'split_filename': coverage['source_filename'], 'split_page': 'UNKNOWN',
                             'source_sha256': coverage['source_sha256'], 'evidence_anchor': anchor}],
                'relationships': [{'type': 'SUPPORTED_BY', 'target_id': source['id']}]}
        note(path, meta, f'# {title}\n\n{tip}\n\nמקור: [[{source["id"]}]].\n\nממתין לאישור; אינו פעיל בבישול.\n')
        records.append({'id': node_id, 'path': path.relative_to(VAULT).as_posix(),
                        'sha256': hashlib.sha256(path.read_bytes()).hexdigest()})
        readable.append(f'## {index}. {title}\n\n{tip}\n\nמקור: [[{source["id"]}]]. פירוט: [[{node_id}]].')
    (DEST / 'supplied-20261108-pending-manifest.json').write_text(
        json.dumps({'status': 'PENDING_HUMAN_APPROVAL', 'records': records}, ensure_ascii=False, indent=2), encoding='utf-8')
    note(DEST / 'Supplied-20261108-Review.md',
         {'id': 'SUPPLIED-20261108-REVIEW', 'type': 'SOURCE_INDEX', 'name': 'סקירת טיפים מהספרים החדשים',
          'domain': 'SOURCES', 'project_scope': 'chef_mind', 'private_owner_id': 'owner',
          'verification_status': 'PRELIMINARY', 'human_review_status': 'PENDING'},
         '# סקירת הטיפים החדשים\n\nעשר יחידות שנבדקו מול עוגנים; הן אינן פעילות וממתינות לאישור מפורש. '
         'אלה ניסוחים מעובדים וכיוונים למתכונים, ולא אישור לכל תוכן הספרים.\n\n'
         'מהספר של Reese לא הופקו טיפים: בפרק הקינוחים נמצאו במפורש אגבה, דבש וסוכר קוקוס, '
         'שאינם תואמים את העדפת בעל המערכת. הקובץ של Baked to Perfection אינו הספר.\n\n'
         + '\n\n'.join(readable) + '\n')
    print(f'Prepared {len(records)} private, inactive suggestions for review')


if __name__ == '__main__':
    build()
