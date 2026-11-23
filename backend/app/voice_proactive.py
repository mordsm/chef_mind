"""Source-bound, opt-down suggestions only during explicitly safe waiting steps."""
import hashlib
import re


def proactive_tip(state, now):
    from app.dish_discovery import raw_review_warning
    from app.practical_knowledge import practical_tips
    from app.voice_context import recipe_context
    context = recipe_context(state)
    index = context['active_index']
    if state['status'] != 'active' or state.get('safety_hold') or state.get('method_warning') or raw_review_warning(state) or index >= len(context['steps']):
        return None
    settings = state.get('voice_preferences', {})
    explicit_frequency = settings.get('tips')
    frequency = explicit_frequency or {'beginner': 'more', 'intermediate': 'normal',
                                       'experienced': 'less'}.get(settings.get('guidance_level'), 'normal')
    if frequency == 'quiet':
        return None
    step = context['steps'][index]
    text = step['instruction']
    if not re.search(r'המתן|המתיני|הנח.*לנוח|מנוחה|תפיחה|צנן|צנני|להתקרר|מקרר', text):
        return None
    if re.search(r'שמן חם|טיגון|טגן|הקפצ|רתיח|סכין|צריב|אש גבוהה', text):
        return None
    history = state.get('voice_tip_history', [])
    cooldown = {'more': 90, 'normal': 180, 'less': 600}.get(frequency, 180)
    if history and now - history[-1]['at'] < cooldown:
        return None
    if sum(row['step_id'] == step['id'] for row in history) >= (2 if explicit_frequency == 'more' else 1):
        return None
    heard = {row['id'] for row in history} | set(settings.get('dismissed_tip_ids', [])) | set(settings.get('requested_tip_ids', []))
    query = ' '.join([state.get('dish_title', ''), *state.get('ingredients', [])])
    for tip in practical_tips(query, state.get('method', '')):
        if not any(word in text for word in tip.get('step_keywords', [])):
            continue
        identity = hashlib.sha256((tip['text'] + tip['source']).encode()).hexdigest()[:24]
        if identity not in heard:
            return {'id': identity, 'text': tip['text'], 'source': tip['source'], 'step_id': step['id']}
    return None
