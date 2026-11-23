"""Reproducible source-text checks for explanatory tips; not safety approval."""
import hashlib
import json

from ingest_mcgee_keys import DEST, SOURCE_ID, VAULT, note

# section, source anchor, title, matching foods, step words, explanation, checkpoint
NOTES = [
    (18, 'Cut vegetables to roughly the same size', 'חיתוך ירקות בגודל דומה', ['ירקות', 'גזר', 'קישוא', 'תפוחי אדמה'], ['חותכים', 'חיתוך', 'קיצוץ'], 'חתוך את הירקות לחתיכות בגודל דומה כדי שיתבשלו בקצב דומה. בדוק גם את החתיכות הגדולות לפני סיום הבישול.', 'בדוק שהחתיכות הגדולות הגיעו למרקם הדרוש.'),
    (18, 'Acid cooking liquids will also slow the softening', 'חומצה וריכוך ירקות', ['ירקות', 'גזר', 'בצל', 'תפוחי אדמה'], ['רוטב', 'עגבניות', 'בישול', 'ריכוך'], 'נוזל חומצי עלול להאט ריכוך ירקות. אם המתכון דורש ירקות רכים, הבא זאת בחשבון לפני הוספת עגבניות, חומץ או לימון.', 'בדוק את רכות הירקות לפני הוספת הרכיב החומצי לפי המתכון.'),
    (18, 'Wash dirty mushrooms just before cooking', 'ניקוי פטריות סמוך לבישול', ['פטריות', 'שמפיניון', 'פורטובלו'], ['ניקוי', 'שטיפה', 'הכנה', 'חותכים'], 'שטוף פטריות מלוכלכות סמוך לבישול. הספר מציין ששטיפה קצרה אינה מסלקת את טעמן או הופכת אותן לספוגות מים.', 'הסר שאריות לכלוך לפני ההכנה.'),
    (18, 'stop the cooking as soon as they reach the desired texture', 'בדיקת מרקם ירקות בזמן הבישול', ['ירקות', 'גזר', 'ברוקולי', 'כרובית'], ['בישול', 'אידוי', 'מרקם', 'בדיקה'], 'בדוק את מרקם הירקות במהלך הבישול, ועצור כשהם מגיעים לרכות הרצויה למנה. זמן בלבד אינו מבטיח את אותו מרקם בכל גודל חיתוך.', 'בדוק חתיכה מייצגת לפני שמסיימים.'),
    (15, 'Dry the food surfaces.', 'ייבוש לפני הקפצה', ['מוקפץ', 'הקפצה', 'ווק'], ['הקפצה', 'ווק', 'צריבה'], 'לפני הקפצה, יבש את פני המרכיבים בהתאם למתכון. הצעד הזה מופיע בספר כחלק מההכנה לווק; הוא אינו אישור לחמם כל מחבת עד עשן.', 'ודא שפני המרכיבים אינם נוטפים מים לפני ההקפצה.'),
    (25, 'Premix the powdery ingredient with cold water', 'פיזור עמילן לפני הסמכת רוטב', ['רוטב', 'מרק', 'קורנפלור', 'עמילן'], ['הסמכה', 'מסמיכים', 'רוטב', 'ערבוב'], 'אל תשפוך עמילן יבש ישר לרוטב חם. ערבב אותו קודם במים קרים לפי המתכון, ואז הוסף לרוטב תוך ערבוב כדי לצמצם גושים.', 'בדוק שהעמילן פוזר לפני ההוספה ושהרוטב חלק אחריה.'),
    (25, 'Add the cheese to hot but not boiling liquid.', 'הוספת גבינה לרוטב בלי רתיחה', ['רוטב גבינה', 'גבינה', 'פונדו'], ['גבינה', 'רוטב', 'ערבוב', 'חימום'], 'גרר את הגבינה דק והוסף אותה לנוזל חם שאינו רותח. הספר ממליץ לצמצם ערבוב כדי להפחית יצירת חוטי חלבון.', 'בדוק שהנוזל אינו רותח ושהגבינה נטמעת ברוטב.'),
    (25, 'Use fine-grained salts in uncooked sauce making', 'מלח דק ברוטב קר', ['מיונז', 'רוטב קר', 'ויניגרט'], ['תיבול', 'מלח', 'ערבוב', 'רוטב'], 'ברוטב שאינו מתבשל השתמש במלח דק, שנמס מהר יותר. ערבב ותן לו להתמוסס לפני שטועמים ומחליטים אם צריך עוד.', 'טעם לאחר שהמלח התמוסס.'),
    (25, 'heat gently, in a broad pan to evaporate', 'צמצום רוטב בכלי רחב', ['רוטב', 'מרק'], ['צמצום', 'מסמיכים', 'רוטב', 'חימום'], 'כשהמטרה היא להסמיך באידוי, חמם בעדינות בכלי רחב וערבב תוך גירוד התחתית כדי להפחית חריכה. עצור כשהסמיכות מתאימה למנה.', 'בדוק סמיכות ואת תחתית הכלי במהלך הצמצום.'),
    (25, 'heat gently just until thickened', 'חימום עדין לרוטב שמוסמך בחלמון', ['חלמון', 'קסטרד', 'רוטב ביצים'], ['הסמכה', 'חימום', 'חלמון', 'רוטב'], 'כדי למתן את מעבר החום לחלמון, ערבב לתוכו תחילה מעט מהרוטב החם, החזר לתערובת וחמם בעדינות עד הסמכה לפי המתכון. זו עצת מרקם, ולא קביעת בטיחות לביצים.', 'בדוק הסמכה והימנע מיצירת גושים.'),
    (33, 'Use the flour specified in a recipe', 'החלפת קמח מחייבת התאמה', ['בצק', 'פאי', 'מאפה', 'בצק פריך'], ['קמח', 'ערבוב', 'בצק', 'הכנה'], 'השתמש בקמח שהמתכון מציין. קמחים נבדלים בחלבון ובספיגת מים, ולכן החלפה עלולה לדרוש שינוי ביחסים ובאופן העבודה.', 'בדוק את מרקם הבצק במקום להוסיף מים אוטומטית.'),
    (34, 'Dry, tough cakes result from baking too long.', 'מניעת אפיית יתר בעוגה', ['עוגה', 'עוגת שוקולד', 'עוגת חמאה'], ['אפייה', 'תנור', 'בדיקה'], 'עוגה יבשה וקשה עלולה להיות תוצאה של אפייה ארוכה מדי. בדוק מוכנות מוקדם יותר לפי סימני המתכון, בלי להסתמך רק על זמן קבוע.', 'בדוק את סימני המוכנות שהמתכון דורש לפני הארכת האפייה.'),
    (38, 'grate or chop it into small pieces', 'חיתוך שוקולד לפני המסה', ['שוקולד', 'גנאש'], ['המסה', 'ממיסים', 'שוקולד'], 'לפני המסה, גרר או קצוץ את השוקולד לחתיכות קטנות. חמם תוך ערבוב ומעקב; השיטה והכמויות ייקבעו לפי המתכון.', 'בדוק שאין חתיכות גדולות בזמן שהשאר מתחמם יתר על המידה.'),
    (38, 'To rescue chocolate that has seized up, add more liquid', 'שוקולד שהתקשה אחרי הוספת נוזל', ['שוקולד', 'גנאש', 'רוטב שוקולד'], ['נוזל', 'גנאש', 'רוטב', 'גושים'], 'מעט מדי נוזל עלול להפוך שוקולד למשחה קשה. במתכון שמיועד לרוטב או לגנאש, הספר מציע הוספת נוזל כדי לפזר מחדש את החלקיקים; זה אינו פתרון לציפוי שצריך להתקשות כשוקולד.', 'בדוק תחילה אם מטרת המתכון היא רוטב או ציפוי מתקשה.'),
    (27, 'starch released from the rice thickens its cooking liquid', 'איך ריזוטו מסמיך', ['ריזוטו'], ['בישול', 'ערבוב', 'ריזוטו'], 'בריזוטו העמילן שהאורז משחרר מסמיך את הנוזל לרוטב. עקוב אחר מרקם הגרגרים והרוטב יחד, והוסף נוזל לפי המתכון.', 'בדוק רכות גרגר וסמיכות של הרוטב, ולא רק כמה נוזל נשאר.'),
    (32, 'much faster at refrigerator temperature', 'מקרר והתיישנות לחם', ['לחם'], ['אחסון', 'שמירה', 'קירור', 'הקפאה'], 'הספר מבחין בין התייבשות לחם לבין התיישנות העמילן: התיישנות מואצת במקרר ואיטית יותר במקפיא. זהו הסבר על מרקם לחם רגיל, ולא כלל אחסון למאפה עם מילוי מתכלה.', 'בחר אחסון לפי סוג הלחם והמילוי; אל תחיל את הטיפ על מאפה ממולא בלי לבדוק.'),
]


def build():
    if (DEST / 'mcgee-keys-approval.json').exists():
        raise ValueError('An approved batch exists; prepare a new revision instead of overwriting it')
    coverage = json.loads((DEST / 'mcgee-keys-coverage.json').read_text(encoding='utf-8'))
    records = []
    for index, (section, anchor, title, foods, words, tip, checkpoint) in enumerate(NOTES, 1):
        source = coverage['sections'][section - 1]
        raw = (VAULT / source['path']).read_text(encoding='utf-8').split('---', 2)[2]
        if ' '.join(anchor.split()) not in ' '.join(raw.split()):
            raise ValueError(f'Anchor missing in section {section}: {anchor}')
        node_id = f'EVD-MCGEE-KEYS-{index:03}'
        relative = f'03_Techniques/{node_id}.md'
        meta = {'id': node_id, 'type': 'EVIDENCE_RECORD', 'name': title, 'domain': 'TECHNIQUES',
                'verification_status': 'PRELIMINARY', 'source_text_checked': True,
                'human_review_status': 'PENDING',
                'review_scope': 'SOURCE_TEXT_AND_SCOPED_INTERPRETATION',
                'scientific_validation': 'NOT_INDEPENDENTLY_VALIDATED',
                'claim_type': 'INTERPRETATION', 'description': tip, 'claim': tip, 'chef_tip': tip,
                'project_scope': 'chef_mind', 'external_publication': False,
                'target_foods': foods, 'tags': foods, 'conditions': {'method_id': ''},
                'checkpoints': [checkpoint], 'step_keywords': words,
                'runtime_use': 'EXPLANATION_ONLY', 'recommended_equipment': [],
                'sources': [{'source_id': SOURCE_ID,
                             'citation': f'McGee, Keys to Good Cooking (2010), EPUB section {section}',
                             'location_label': f'יחידת EPUB {section} · {source["epub_member"]}',
                             'split_filename': 'source.azw3', 'split_page': 'UNKNOWN',
                             'epub_member': source['epub_member'],
                             'source_sha256': coverage['source_sha256'],
                             'evidence_anchor': anchor,
                             'anchor_sha256': hashlib.sha256(anchor.encode()).hexdigest()}],
                'relationships': [{'type': 'SUPPORTED_BY', 'target_id': source['id']},
                                  {'type': 'SUPPORTED_BY', 'target_id': SOURCE_ID}]}
        note(VAULT / relative, meta, f'# {title}\n\n{tip}\n\nאחרי הפעולה: {checkpoint}\n\n'
             f'מקור: [[{source["id"]}]] · [[{SOURCE_ID}]].\n\n'
             'ניסוח מעובד בעברית שנבדק מול עוגן בספר. אינו פרוטוקול בטיחות או אישור אנושי לכל תוכן הספר.\n')
        records.append({'id': node_id, 'path': relative,
                        'sha256': hashlib.sha256((VAULT / relative).read_bytes()).hexdigest()})
    path = DEST / 'reviewed-manifest.json'
    manifest = json.loads(path.read_text(encoding='utf-8')) if path.exists() else {'records': []}
    manifest['records'] = [r for r in manifest['records'] if not r['id'].startswith('EVD-MCGEE-KEYS-')]
    path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
    (DEST / 'mcgee-keys-pending-manifest.json').write_text(
        json.dumps({'status': 'PENDING_HUMAN_APPROVAL', 'records': records}, ensure_ascii=False, indent=2),
        encoding='utf-8')
    note(DEST / 'McGee-Keys-Practical-Tips.md',
         {'id': 'INDEX-MCGEE-KEYS-TIPS', 'type': 'SOURCE_INDEX', 'name': 'טיפים מתוך Keys to Good Cooking',
          'domain': 'SOURCES', 'project_scope': 'chef_mind', 'verification_status': 'PRELIMINARY'},
         '# טיפים הממתינים לאישורך\n\n'
         'מצב: ממתין לאישור אנושי. הטיפים אינם נמצאים במאגר הטיפים הפעיל. '
         'בדיקת עוגנים על ידי המערכת אינה אישור שלך. הספר והטיוטות נשארים באובסידיאן.\n\n'
         'אפשר לאשר את כל החבילה, לאשר יחידות מסוימות או לבקש תיקונים. '
         'האישור יאפשר הצגת הסברים מותאמים בלבד; הוא לא יהפוך אותם לספי בטיחות.\n\n'
         + '\n\n'.join(
             f'## {i}. {row[2]}\n\n{row[5]}\n\nאחרי הפעולה: {row[6]}\n\n'
             f'התאמה: {", ".join(row[3])}. מקור: [[BOOK-MCGEE-KEYS-SEC-{row[0]:03}]]. '
             f'פרטי העוגן והניסוח: [[{record["id"]}]].'
             for i, (row, record) in enumerate(zip(NOTES, records, strict=True), 1)) + '\n')
    print(f'Prepared {len(records)} explanatory tips pending human approval; none activated')


if __name__ == '__main__':
    build()
