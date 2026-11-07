"""Explicit acquisition path when a complete dish plan is missing."""
import re
from urllib.parse import urlencode

SAFETY_URL='https://www.foodsafety.gov/keep-food-safe/food-safety-by-type-food'


def raw_review_warning(state):
    title=state['dish_title'].casefold()
    if not re.search(r'קרפ[צץ].?יו|carpaccio',title):return ''
    items=' '.join([title,*state.get('ingredients',[])]).casefold()
    animal=bool(re.search(r'בקר|עוף|דג|סלמון|טונה|דניס|בשר|beef|fish|salmon|tuna|meat|chicken',items))
    vegetable=bool(re.search(r'סלק|קישוא|פטריות|עגבני|beet|zucchini|mushroom|tomato',items))
    if vegetable and not animal:return ''
    return ('לפני הכנה: האם הקרפצ׳יו מבשר, מדג או מירקות? צרף מתכון לדוגמה ורשימת רכיבים. '
            'אם מדובר בבשר או בדג נא, קיימים סיכוני מזון נא. מתכון מיובא אינו אישור בטיחות; '
            'טרם הוגדר כאן תהליך מאומת להכנה ולהגשה של המנה הנאה.')


def discovery(state):
    needs=not state.get('custom_steps') and not state.get('recipe_snapshot')
    title=state['dish_title']
    query=title+' מתכון'
    reading=[]
    if re.search(r'קרפ[צץ].?יו|carpaccio',title,re.IGNORECASE):
        reading=[{'title':'The Silver Spoon — Phaidon','url':'https://www.phaidon.com/en-us/products/the-silver-spoon-2569',
                  'scope':'ספר לעיון. תוצאת חיפוש של אינדקס Eat Your Books מציינת Carpaccio Cipriani בספר; הדף ותוכן המתכון המלא לא נקראו ולא אושרו.',
                  'catalog_url':'https://www.eatyourbooks.com/library/recipes/178994/carpaccio-cipriani-arrigo-cipriani',
                  'verified_on':'2026-11-07','usage':'further_reading_not_action_evidence'}]
    return {'needs_recipe':needs,'request':'עדיין אין לי תוכנית מלאה למנה הזו. הדבק מתכון לדוגמה עם כותרות ״מצרכים״ ו״אופן הכנה״, או צרף קישור. אציג את הפירוק לבדיקה לפני השמירה.',
            'safety_warning':raw_review_warning(state),'safety_source':SAFETY_URL,'reading':reading,
            'search_url':'https://www.google.com/search?'+urlencode({'q':query}),
            'book_search_url':'https://www.google.com/search?'+urlencode({'q':title+' cookbook recipe book'})}
