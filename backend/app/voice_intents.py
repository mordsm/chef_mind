"""Deterministic Hebrew cooking intents; no model call or state mutation."""
import re

from app.voice_context import normalize

COMMANDS = {
    'START_COOKING': ['התחל', 'התחלי', 'נתחיל', 'התחל בישול', 'התחילי בישול'],
    'DISMISS_TIP': ['הבנתי אל תחזור על זה', 'הבנתי אל תחזרי על זה', 'אל תחזור על זה', 'אל תחזרי על זה'],
    'REVIEWED_KNOWLEDGE': ['ידע שנבדק', 'ידע בדוק', 'מהידע שנבדק', 'תן לי ידע שנבדק', 'תני לי ידע שנבדק', 'מה הידע שנבדק', 'ידע לשלב הנוכחי', 'מידע בדוק'],
    'REQUESTED_TIP': ['טיפ', 'טיפים', 'תן לי טיפ', 'תני לי טיפ', 'תן לי טיפים', 'תני לי טיפים', 'טיפ לשלב הנוכחי', 'יש לך טיפ', 'מה הטיפ'],
    'LIST_INGREDIENTS': ['מרכיבים', 'הצג מרכיבים', 'הצג את המרכיבים', 'רשימת מרכיבים', 'רכיבים', 'מצרכים', 'מה צריך למנה', 'מה צריך למתכון', 'מה המרכיבים', 'רשימת מצרכים'],
    'NEXT_STEP': ['הבא', 'שלב הבא', 'השלב הבא', 'תמשיכי לשלב הבא', 'תמשיך לשלב הבא'],
    'CONFIRM_DONE': ['כן', 'כן סיימתי', 'סיימתי', 'גמרתי', 'בוצע', 'ביצעתי', 'כן ביצעתי',
                     'עשיתי', 'כן עשיתי', 'כן בוצע', 'סיימתי את השלב', 'ביצעתי את השלב'],
    'NOT_DONE': ['לא', 'עוד לא', 'לא סיימתי'],
    'SKIP_STEP': ['דלג', 'דלגי', 'דלגי על השלב', 'דלג על השלב', 'תעברי הלאה', 'תעבור הלאה'],
    'PREVIOUS_STEP': ['חזרה', 'חזרי אחורה', 'חזור אחורה', 'השלב הקודם', 'שלב קודם', 'חזרי לשלב הקודם', 'חזור לשלב הקודם', 'קודם'],
    'REPEAT_STEP': ['שוב', 'חזרי', 'חזור', 'תחזרי על השלב', 'תחזור על השלב', 'חזרי על השלב'],
    'CURRENT_STEP': ['איפה אני', 'איפה אנחנו', 'מה עושים עכשיו', 'מה השלב הנוכחי'],
    'PAUSE_COOKING': ['השהיה', 'השהי את הבישול'],
    'RESUME_COOKING': ['המשך', 'המשיכי', 'המשך בישול', 'המשיכי בבישול'],
    'LIST_QUANTITIES': ['כמויות', 'הכמויות'],
    'HOW': ['איך', 'איך עושים את זה', 'איך לבצע'],
    'EXPAND_CURRENT': ['תפרטי', 'תפרט'],
    'BRIEF_CURRENT': ['בקצרה', 'בקיצור'],
    'GUIDANCE_BEGINNER': ['רמת מתחיל', 'הדרכה למתחילים'],
    'GUIDANCE_INTERMEDIATE': ['רמת ביניים', 'הדרכה בינונית'],
    'GUIDANCE_EXPERIENCED': ['רמת מנוסה', 'הדרכה למנוסים'],
    'STOP_SPEECH': ['עצור', 'עצרי', 'שקט', 'די', 'עצור לדבר', 'תפסיקי לדבר'],
    'EXPLAIN': ['למה', 'תסבירי', 'תסביר', 'תרחיבי', 'תרחיב'],
}


def route_intent(text, confidence=None):
    normalized = normalize(text)
    normalized = re.sub(r'^(?:השף|שף)\s+', '', normalized)
    for intent, variants in COMMANDS.items():
        if normalized in variants:
            if confidence is not None and confidence < .6 and intent != 'STOP_SPEECH':
                return {'intent': 'CLARIFY', 'text': 'לא שמעתי בבירור. חזור על הפקודה או תקן את התמלול.'}
            return {'intent': intent}
    if confidence is not None and confidence < .6:
        return {'intent': 'CLARIFY', 'text': 'לא שמעתי בבירור. חזור על השאלה או תקן את התמלול.'}
    from app.voice_timing import timer_intent
    timer = timer_intent(normalized)
    if timer:
        return timer
    if normalized in ('פחות טיפים', 'יותר טיפים', 'מצב שקט', 'טיפים רגילים'):
        return {'intent': 'TIP_PREFERENCE', 'value': {'פחות טיפים': 'less', 'יותר טיפים': 'more',
                                                   'מצב שקט': 'quiet', 'טיפים רגילים': 'normal'}[normalized]}
    if normalized in ('שמרי את המתכון', 'שמור את המתכון'):
        return {'intent': 'SAVE_RECIPE'}
    if normalized in ('בטלי את הבישול', 'בטל את הבישול'):
        return {'intent': 'CANCEL_COOK'}
    match = re.fullmatch(r'(?:כמה|מה הכמות של)\s+(.+)', normalized)
    if match:
        ingredient = match[1]
        scope = 'unspecified'
        for suffix, value in [('בכל המתכון', 'total'), ('בסך הכול', 'total'), ('בסך הכל', 'total'),
                              ('בשלב הנוכחי', 'step'), ('עכשיו', 'step'), ('נשאר', 'remaining')]:
            if ingredient.endswith(' ' + suffix):
                ingredient, scope = ingredient[:-len(suffix)].strip(), value
                break
        return {'intent': 'INGREDIENT_QUANTITY', 'ingredient': ingredient, 'scope': scope}
    if normalized in ('עכשיו', 'בסך הכול', 'בסך הכל', 'בכל המתכון'):
        return {'intent': 'QUANTITY_SCOPE', 'scope': 'step' if normalized == 'עכשיו' else 'total'}
    if any(word in normalized for word in ('מחק', 'מחיק', 'בטל', 'בטלי', 'עצור את הטיימר', 'עצור את הבישול')):
        return {'intent': 'CLARIFY', 'text': 'הפקודה הזאת עדיין אינה נתמכת במצב הקולי. השתמש בכפתור המתאים; הבישול והמתכון לא שונו.'}
    return {'intent': 'EXPLAIN' if normalized == 'למה עושים את זה' else 'FREE_QUESTION'}
