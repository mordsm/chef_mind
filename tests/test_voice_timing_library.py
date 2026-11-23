from copy import deepcopy

import pytest
from app.coach import CoachCommand, JourneyState, apply_command
from app.recipe_import import snapshot
from app.voice_intents import route_intent
from app.voice_proactive import proactive_tip


def prepared():
    state = apply_command(None, CoachCommand(action='start_custom', dish_title='מתכון בדיקה'))
    recipe = snapshot('מתכון בדיקה', '', ['2 כפיות מלח'], ['ערבב בקערה.', 'המתן עד שהתערובת תתקרר.'], 'pasted')
    return apply_command(state, CoachCommand(action='attach_recipe', recipe_snapshot=recipe, expected_revision=state['revision']))


def command(state, text='', now=1000, **extra):
    return apply_command(state, CoachCommand(action='voice', message=text, expected_revision=state['revision'], **extra), now)


@pytest.mark.parametrize('text,seconds', [('תפעילי טיימר לחמש דקות', 300), ('טיימר לחצי שעה', 1800),
                                        ('הפעל טיימר לאורז ל10 דקות', 600), ('טיימר לשתי שעות', 7200)])
def test_explicit_hebrew_timer_duration(text, seconds):
    routed = route_intent(text)
    assert routed['intent'] == 'TIMER' and routed['seconds'] == seconds


def test_timers_expire_once_without_completing_steps():
    state = command(prepared(), 'תפעילי טיימר לחמש דקות')
    timer_id = state['voice_timers'][0]['id']
    revision = state['revision']
    early = command(state, now=1100, voice_signal='timer_due', voice_timer_id=timer_id)
    assert early['revision'] == revision and early['voice_reply']['noop']
    state = command(state, now=1301, voice_signal='timer_due', voice_timer_id=timer_id)
    assert state['voice_timers'][0]['status'] == 'expired'
    assert state['completed_step_ids'] == [] and state['current_step'] == 0
    duplicate = command(state, now=1400, voice_signal='timer_due', voice_timer_id=timer_id)
    assert duplicate['revision'] == state['revision'] and duplicate['voice_reply']['noop']
    state = command(state, 'טיימר לחמש דקות', now=1500)
    state = command(state, 'עצור את הטיימר', now=1501)
    assert state['voice_timers'][-1]['status'] == 'cancelled'
    JourneyState.model_validate(state)


def test_timer_ambiguity_and_negated_requests_do_not_act():
    state = command(prepared(), 'טיימר לאורז לחמש דקות')
    state = command(state, 'טיימר לפסטה לעשר דקות')
    state = command(state, 'בטלי את הטיימר')
    assert all(timer['status'] == 'running' for timer in state['voice_timers'])
    state = command(state, 'בטלי את הטיימר לאורז')
    assert state['voice_timers'][0]['status'] == 'cancelled'
    assert route_intent('אל תפעילי טיימר לחמש דקות')['intent'] != 'TIMER'
    assert route_intent('טיימר ל999 שעות')['intent'] == 'CLARIFY'


def test_proactive_tips_are_scoped_and_throttled(monkeypatch):
    state = prepared()
    state['current_step'] = 1
    monkeypatch.setattr('app.practical_knowledge.practical_tips', lambda *args: [
        {'text': 'הנח לתערובת להתקרר לפני הערבוב.', 'source': 'checked-note#hash', 'step_keywords': ['תתקרר']}])
    tip = proactive_tip(state, 1000)
    assert tip
    state['voice_tip_history'] = [{'id': tip['id'], 'step_id': tip['step_id'], 'at': 1000}]
    assert proactive_tip(state, 1050) is None
    assert proactive_tip(state, 2000) is None  # Same step/knowledge is not repeated.
    state['voice_tip_history'] = []
    state['voice_preferences'] = {'requested_tip_ids': [tip['id']]}
    assert proactive_tip(state, 3000) is None
    state['voice_preferences'] = {'tips': 'quiet'}
    assert proactive_tip(state, 3000) is None
    state['voice_preferences'] = {}
    state['custom_steps'][1]['instruction'] = 'טגן בשמן חם והמתן.'
    assert proactive_tip(state, 3000) is None


def test_guidance_level_controls_default_tip_frequency_without_overriding_preference(monkeypatch):
    state = prepared()
    state['current_step'] = 1
    monkeypatch.setattr('app.practical_knowledge.practical_tips', lambda *args: [
        {'text': 'הנח לתערובת להתקרר.', 'source': 'checked-note#hash', 'step_keywords': ['תתקרר']}])
    state['voice_tip_history'] = [{'id': 'other', 'step_id': 'another-step', 'at': 100}]
    state['voice_preferences'] = {'guidance_level': 'beginner'}
    assert proactive_tip(state, 300)
    state['voice_preferences'] = {'guidance_level': 'experienced'}
    assert proactive_tip(state, 300) is None
    state['voice_preferences']['tips'] = 'more'
    assert proactive_tip(state, 300)
    state['voice_preferences'] = {'guidance_level': 'beginner'}
    state['voice_tip_history'][0]['step_id'] = state['custom_steps'][1]['id']
    assert proactive_tip(state, 300) is None


def test_cancel_cook_does_not_delete_recipe():
    state = command(prepared(), 'בטלי את הבישול')
    assert state['cooking_cancelled'] and state['status'] == 'completed'
    assert state['recipe_snapshot'] is not None


def test_private_library_rating_history_default_and_immutable_source(env):
    client, headers = env['client'], env['headers']
    recipe = prepared()['recipe_snapshot']

    def change(**body):
        response = client.post('/v1/recipes/library', headers=headers, json=body)
        assert response.status_code == 200, response.text
        return response.json()

    assert client.get('/v1/recipes/library').status_code in (401, 403)
    assert client.get('/v1/recipes/library', headers=headers).json()['items'] == []
    saved = change(action='save', recipe=recipe)
    renamed = change(action='metadata', recipe_id=recipe['id'], display_name='כנפי הודו',
                     aliases=['כנפיים הודו', 'הכנפיים שלי'])
    assert renamed['display_name'] == 'כנפי הודו'
    assert renamed['aliases'] == ['כנפיים הודו', 'הכנפיים שלי']
    assert renamed['original'] == recipe
    reloaded = client.get('/v1/recipes/library', headers=headers).json()['items'][0]
    assert reloaded['aliases'] == renamed['aliases']
    change(action='assess', recipe_id=recipe['id'], score=4, cook_again=True, note='טוב')
    change(action='assess', recipe_id=recipe['id'], score=3, note='אחרי הארוחה שיניתי את דעתי')
    change(action='favorite', recipe_id=recipe['id'], favorite=True)
    change(action='default', recipe_id=recipe['id'], dish='הסלט שלי')
    edited = deepcopy(recipe)
    edited['ingredients'] = ['4 כפיות מלח']
    edited['id'] = 'personal-version'
    result = change(action='version', recipe_id=recipe['id'], recipe=edited, note='ניסיון אישי')
    assert result['original']['ingredients'] == recipe['ingredients']
    assert len(result['assessments']) == 2 and result['favorite']
    assert result['versions'][0]['based_on_original_id'] == recipe['id']
    assert client.get('/v1/recipes/library', headers=env['other']).json()['items'] == []
    assert client.post('/v1/recipes/library', headers=headers, json={
        'action': 'favorite', 'recipe_id': recipe['id'], 'expected_revision': saved['revision'], 'favorite': False}).status_code == 409
    state = client.post('/v1/coach/events', headers=headers, json={'action': 'start_custom', 'dish_title': 'הסלט שלי'}).json()
    assert state['recipe_snapshot']['id'] == recipe['id']
    change(action='default', recipe_id=recipe['id'], version_id=edited['id'], dish='הגרסה האישית שלי')
    state = client.post('/v1/coach/events', headers=headers, json={'action': 'start_custom', 'dish_title': 'הגרסה האישית שלי'}).json()
    assert state['recipe_snapshot']['ingredients'] == edited['ingredients']


def test_recipe_content_edit_preserves_source_history_and_access(env):
    client, headers = env['client'], env['headers']
    recipe = prepared()['recipe_snapshot']
    saved = client.post('/v1/recipes/library', headers=headers,
                        json={'action': 'save', 'recipe': recipe}).json()
    edited = deepcopy(recipe)
    edited['ingredients'] = ['3 מלפפונים']
    body = {'action': 'edit', 'recipe_id': recipe['id'], 'recipe': edited,
            'expected_revision': saved['revision']}
    assert client.post('/v1/recipes/library', headers=env['other'], json=body).status_code == 404
    response = client.post('/v1/recipes/library', headers=headers, json=body)
    assert response.status_code == 200, response.text
    row = response.json()
    assert row['original'] == recipe
    assert row['edited_recipe'] == edited
    assert row['edit_history'][0]['recipe'] == recipe
    assert client.post('/v1/recipes/library', headers=headers, json=body).status_code == 409
    body['expected_revision'] = row['revision']
    body['recipe'] = {**edited, 'id': 'wrong-recipe'}
    assert client.post('/v1/recipes/library', headers=headers, json=body).status_code == 422
    reloaded = client.get('/v1/recipes/library', headers=headers).json()['items'][0]
    assert reloaded['edited_recipe'] == edited
    assert len(reloaded['edit_history']) == 1
    restored = client.post('/v1/recipes/library', headers=headers, json={
        'action': 'edit', 'recipe_id': recipe['id'], 'recipe': recipe,
        'expected_revision': reloaded['revision'],
    })
    assert restored.status_code == 200
    assert restored.json()['edited_recipe'] == recipe
    assert restored.json()['edit_history'][-1]['recipe'] == edited
    assert restored.json()['original'] == recipe


def test_personal_version_ids_must_be_unique(env):
    client, headers = env['client'], env['headers']
    recipe = prepared()['recipe_snapshot']
    saved = client.post('/v1/recipes/library', headers=headers, json={'action': 'save', 'recipe': recipe}).json()
    body = {'action': 'version', 'recipe_id': recipe['id'], 'recipe': recipe, 'expected_revision': saved['revision']}
    assert client.post('/v1/recipes/library', headers=headers, json=body).status_code == 422
    body['recipe'] = {**recipe, 'id': 'personal-unique'}
    created = client.post('/v1/recipes/library', headers=headers, json=body)
    assert created.status_code == 200
    body['expected_revision'] = created.json()['revision']
    assert client.post('/v1/recipes/library', headers=headers, json=body).status_code == 422


def test_voice_save_really_saves_without_automatically_saving_preview(env):
    client, headers = env['client'], env['headers']
    state = client.post('/v1/coach/events', headers=headers, json={'action': 'start_custom', 'dish_title': 'מתכון בדיקה'}).json()
    state = client.post('/v1/coach/events', headers=headers, json={'action': 'attach_recipe', 'journey_id': state['id'],
        'expected_revision': state['revision'], 'recipe_snapshot': prepared()['recipe_snapshot']}).json()
    assert client.get('/v1/recipes/library', headers=headers).json()['items'] == []
    response = client.post('/v1/coach/events', headers=headers, json={'action': 'voice', 'journey_id': state['id'],
        'expected_revision': state['revision'], 'message': 'שמרי את המתכון'})
    assert response.status_code == 200, response.text
    items = client.get('/v1/recipes/library', headers=headers).json()['items']
    assert len(items) == 1 and items[0]['recipe_id'] == state['recipe_snapshot']['id']
