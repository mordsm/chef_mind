"""Read-only recipe context; amounts remain quoted source data."""
import re


def normalize(text):
    text = re.sub(r'[\u0591-\u05c7]', '', text.casefold())
    return ' '.join(re.findall(r'[\w]+', text))


def recipe_context(state):
    from app.coach import RECIPES
    recipe = state.get('recipe_snapshot') or {}
    steps = state.get('custom_steps', []) if state.get('workflow') == 'user' else RECIPES[state['recipe_id']]['steps']
    resolved = {*state.get('completed_step_ids', []), *state.get('skipped_step_ids', [])}
    current_index = state['current_step']
    revisited = (0 <= current_index < len(steps) and
                 state.get('voice_navigation', {}).get('revisit_step_id') == steps[current_index]['id'])
    active_index = len(steps) if steps and all(step['id'] in resolved for step in steps) and not revisited else current_index
    current_id = steps[active_index]['id'] if active_index < len(steps) else ''
    current_source = next((step for step in recipe.get('steps', []) if step['id'] == current_id), {})
    return {'recipe_id': recipe.get('id', state['recipe_id']),
            'version': recipe.get('source_sha256', ''), 'steps': steps,
            'ingredients': recipe.get('ingredients', state.get('ingredients', [])),
            'ingredient_details': recipe.get('ingredient_details', []),
            'active_index': active_index, 'step_amounts': current_source.get('ingredient_amounts', [])}


def quantity_reply(context, ingredient, scope):
    query = normalize(ingredient)
    matches = [raw for raw in context['ingredients'] if query and
               (' ' + query + ' ') in (' ' + normalize(raw) + ' ')]
    if not matches and query.startswith('ה'):
        query = query.removeprefix('ה')
        matches = [raw for raw in context['ingredients'] if query and
                   (' ' + query + ' ') in (' ' + normalize(raw) + ' ')]
    if not matches:
        return 'לא מצאתי רכיב כזה ברשימת המתכון. אמור את שם הרכיב כפי שהוא מופיע במתכון.'
    if scope == 'remaining':
        return 'לא נרשמו כמויות השימוש בפועל, ולכן איני יודע כמה נשאר.'
    if scope == 'step':
        amounts = [item for item in context.get('step_amounts', []) if query in normalize(item['ingredient'])]
        if amounts:
            return 'בשלב הזה, לפי המתכון: ' + '; '.join(' '.join([item['quantity'], item['unit'], item['ingredient']]) for item in amounts) + '.'
        return 'המתכון לא מגדיר כמות מובנית לרכיב בשלב הזה. אפשר לשאול על הכמות בכל המתכון.'
    mentions = sum((' ' + query + ' ') in (' ' + normalize(step['instruction']) + ' ') for step in context['steps'])
    if scope == 'unspecified' and (len(matches) > 1 or mentions > 1):
        return 'עכשיו או בסך הכול? אמור למשל: כמה ' + ingredient + ' בכל המתכון.'
    if len(matches) > 1:
        return 'הכמויות שמופיעות במקור, ללא חיבור ביניהן: ' + '; '.join(matches) + '.'
    raw = matches[0]
    detail = next((d for d in context['ingredient_details'] if d.get('raw') == raw), {})
    if detail.get('quantity') == 'UNKNOWN' or (not detail and not re.search(r'[\d¼½¾⅓⅔⅛⅜⅝⅞]', raw)):
        return 'במקור כתוב: ' + raw + '. לא צוינה כמות מספרית; אין לי כמות להשלים.'
    return 'בכל המתכון, לפי המקור: ' + raw + '.'
