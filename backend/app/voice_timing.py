"""Explicit Hebrew timer requests; deterministic and bounded."""
import re

WORDS = {'אחת': 1, 'אחד': 1, 'שתי': 2, 'שניים': 2, 'שתיים': 2, 'שלוש': 3, 'שלושה': 3,
         'ארבע': 4, 'ארבעה': 4, 'חמש': 5, 'חמישה': 5, 'שש': 6, 'שישה': 6,
         'שבע': 7, 'שמונה': 8, 'תשע': 9, 'עשר': 10, 'עשרה': 10, 'עשרים': 20, 'שלושים': 30}


def timer_intent(text):
    if text in ('כמה זמן נשאר', 'כמה זמן נשאר בטיימר', 'מה מצב הטיימרים', 'טיימרים'):
        return {'intent': 'TIMER_STATUS'}
    match = re.fullmatch(r'(?:עצור|עצרי|בטל|בטלי) (?:את )?ה?טיימר(?: (?:של |ל)?(.+))?', text)
    if match:
        return {'intent': 'TIMER_CANCEL', 'label': (match[1] or '').strip()}
    match = re.fullmatch(r'(?:(?:תפעילי|תפעיל|הפעילי|הפעל|שימי|שים) )?(?:טיימר|תזכורת) (.+)', text)
    if not match:
        return None
    rest = match[1]
    for phrase, seconds in [('חצי שעה', 1800), ('רבע שעה', 900), ('חצי דקה', 30), ('שעה', 3600), ('דקה', 60)]:
        if rest in (phrase, 'ל' + phrase):
            return {'intent': 'TIMER', 'seconds': seconds, 'label': 'טיימר'}
    number = r'(\d+|' + '|'.join(WORDS) + r')'
    amount = re.search(r'(?:ל|לעוד )?' + number + r' (שניות|שנייה|שניה|דקות|דקה|שעות|שעה)$', rest)
    if not amount:
        return {'intent': 'CLARIFY', 'text': 'לכמה זמן? אמור למשל: תפעילי טיימר לחמש דקות.'}
    value = int(amount[1]) if amount[1].isdigit() else WORDS[amount[1]]
    seconds = value * (3600 if amount[2].startswith('שע') else 60 if amount[2].startswith('דק') else 1)
    label = rest[:amount.start()].strip().removeprefix('ל').strip() or 'טיימר'
    if not 1 <= seconds <= 14400 or len(label) > 80:
        return {'intent': 'CLARIFY', 'text': 'אפשר להגדיר טיימר בין שנייה לארבע שעות. אמור זמן מפורש.'}
    return {'intent': 'TIMER', 'seconds': seconds, 'label': label}
