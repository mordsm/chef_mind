"""Current-operation notes and persistent dismissal identities."""
import hashlib
import re


def tip_identity(tip):
    return hashlib.sha256((tip['text'] + tip['source']).encode()).hexdigest()[:24]


def current_tips(state, current):
    if not current:
        return []
    dismissed = state.get('voice_preferences', {}).get('dismissed_tip_ids', [])
    instruction = current.get('instruction', '')
    tips = [tip for tip in (state.get('context') or {}).get('tips', [])
            if tip.get('practical') and tip.get('source_ids')
            and any(word in instruction for word in tip.get('step_keywords', []))]
    if re.search(r'צלה|צולים|צלי|במהלך הצלייה', instruction):
        tips = [tip for tip in tips if not re.search(r'לפני (?:הצלייה|צלייה)|להמליח מראש', tip['text'])]
    return [tip for tip in tips if tip_identity(tip) not in dismissed][:3]


def refresh_tip_view(state):
    from app.voice_context import recipe_context
    context = recipe_context(state)
    steps, index = context['steps'], context['active_index']
    current = steps[index] if index < len(steps) else None
    navigation = state.setdefault('voice_navigation', {})
    navigation['current_tips'] = current_tips(state, current)
    recipe = state.get('recipe_snapshot') or {}
    source_step = next((step for step in recipe.get('steps', []) if current and step['id'] == current['id']), {})
    note = {'text': source_step.get('before_tip', ''), 'source': recipe.get('url', '')}
    navigation['recipe_tip'] = note['text'] if note['text'] and note['source'] and tip_identity(note) not in state.get('voice_preferences', {}).get('dismissed_tip_ids', []) else ''
