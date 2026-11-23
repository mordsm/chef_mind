"""Private, owner-requested Obsidian export of the saved dish and its recipe."""
import hashlib
from datetime import UTC, datetime

import yaml


def cooking_note(state, owner_id):
    recipe = state.get('recipe_snapshot') or {}
    meta = {'id': 'COOKING-NOTE-' + hashlib.sha256(state['id'].encode()).hexdigest()[:24],
            'type': 'COOKING_LOG', 'name': state['dish_title'], 'project_scope': 'chef_mind',
            'private_owner_id': owner_id, 'updated_at': datetime.now(UTC).isoformat(),
            'recipe_review_status': 'USER_REFERENCE_NOT_VALIDATED', 'recipe_url': recipe.get('url', '')}
    lines = ['# ' + state['dish_title'], '', '## המתכון שנבחר', '', recipe.get('url', '')]
    lines += ['- ' + x for x in recipe.get('ingredients', state.get('ingredients', []))]
    lines += ['', '## פעולות ההכנה', '']
    for i, step in enumerate(state.get('custom_steps', []), 1):
        lines.append(f'{i}. {step["instruction"]}')
    if recipe.get('book_source'):
        lines += ['', 'מקור: ' + recipe['book_source']['citation']]
    lines += ['', '## שאלות ותשובות', '']
    for message in state.get('assistant_history', []):
        lines += [('שאלה: ' if message['role'] == 'user' else 'תשובה: ') + message['content'], '']
    tips = state.get('assistant_tips', {})
    if tips.get('text'):
        lines += ['## טיפים והצעות מהמודל', '', tips['text']]
    if state.get('voice_metrics'):
        lines += ['', '## שימוש בממשק הקולי', '',
                  'פקודות מקומיות: ' + str(state['voice_metrics'].get('local', 0)),
                  'הפניות למודל: ' + str(state['voice_metrics'].get('llm', 0)),
                  'מדדים אלה מתארים ניתוב פקודות; הם אינם מדד לדיוק זיהוי הדיבור או לבטיחות הבישול.']
    if state.get('model_usage'):
        lines += ['', 'ניסיונות קריאה לעוזר המודל לפי ספק וסיבה:']
        lines += ['- ' + str(key) + ': ' + str(value) for key, value in state['model_usage'].items()]
        lines += ['הספירה כוללת ניסיונות שלא הצליחו ואינה כוללת זיהוי מנה או שירותי דיבור.']
    for timer in state.get('voice_timers', []):
        lines += ['', 'טיימר: ' + timer['label'] + ' — ' + timer['status'] + '; יעד לפי שעון המערכת: ' + str(timer['deadline'])]
    for item in state.get('voice_tip_history', []):
        lines += ['', 'מקור טיפ שהוצג בסשן: ' + item.get('source', '')]
    return '---\n' + yaml.safe_dump(meta, allow_unicode=True, sort_keys=False) + '---\n\n' + '\n'.join(lines) + '\n'


def save_cooking_note(vault_root, state, owner_id):
    target = vault_root / 'Culinary-Knowledge/08_Cooking-Logs'
    target.mkdir(parents=True, exist_ok=True)
    path = target / ('cooking-' + hashlib.sha256((owner_id + ':' + state['id']).encode()).hexdigest()[:24] + '.md')
    path.write_text(cooking_note(state, owner_id), encoding='utf-8')
    return {'saved': True, 'relative_path': path.relative_to(vault_root).as_posix()}
