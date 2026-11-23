import json

import pytest
from app.coach import CoachCommand, JourneyState, apply_command
from app.knowledge import DomainError
from app.recipe_import import snapshot
from app.starter_recipes import starter_recipe


def command(state, text):
    return apply_command(state, CoachCommand(action='voice', message=text, expected_revision=state['revision']))


def start(**kwargs):
    return apply_command(None, CoachCommand(action='start_custom', dish_title='חצילים בטחינה', **kwargs))


def test_grounded_starter_preserves_source_and_canonical_order():
    state = start()
    recipe = state['recipe_snapshot']
    assert recipe['acquisition'] == 'source_adapted'
    assert recipe['review_status'] == 'USER_REFERENCE_NOT_VALIDATED'
    assert recipe['url'].startswith('https://www.10dakot.co.il/')
    assert state['ingredients'] == recipe['ingredients']
    assert [step['instruction'] for step in state['custom_steps']] == [step['text'] for step in recipe['steps']]
    assert not start(ingredients=['חציל'])['recipe_snapshot']
    assert starter_recipe('מנה לא מוכרת') is None


def test_start_is_local_and_never_marks_execution_or_ignores_pause():
    state = start()
    for text in ['התחֵל', 'התחילי בישול']:
        state = command(state, text)
        assert state['voice_reply']['intent'] == 'START_COOKING'
        assert state['voice_reply']['route'] == 'local'
        assert state['current_step'] == 0 and not state['completed_step_ids']
    assert command(state, 'כן')['current_step'] == 1
    state = apply_command(state, CoachCommand(action='pause', expected_revision=state['revision']))
    assert 'פעיל' in command(state, 'התחל')['voice_reply']['text']


def test_dismissal_persists_and_current_tip_matches_display_without_review_claim():
    state = command(start(), 'השלב הבא')
    assert state['current_step'] == 1
    state = command(state, 'תן לי טיפ')
    note = state['voice_reply']['text']
    assert note == state['voice_navigation']['recipe_tip']
    assert 'מזלג' in note and 'לפני הצלייה' not in note
    state = command(state, 'הבנתי, אל תחזור על זה')
    assert state['voice_reply']['intent'] == 'DISMISS_TIP'
    state = JourneyState.model_validate(json.loads(json.dumps(state))).model_dump()
    assert not state['voice_navigation']['recipe_tip']
    state = command(state, 'תן לי טיפ')
    assert state['voice_reply']['text'] != note
    assert state['current_step'] == 1
    assert not command(state, 'ידע שנבדק')['voice_reply']['source']


def test_starter_ingredient_avoidance_and_low_confidence():
    with pytest.raises(DomainError):
        start(allergies=['טחינה'])
    state = start()
    result = apply_command(state, CoachCommand(action='voice', message='התחל', voice_confidence=0.2, expected_revision=state['revision']))
    assert result['voice_reply']['intent'] == 'CLARIFY'
    assert not result['completed_step_ids']


def test_saved_authenticated_recipe_takes_precedence_over_starter(env):
    client, headers = env['client'], env['headers']
    def event(**body):
        response = client.post('/v1/coach/events', headers=headers, json=body)
        assert response.status_code == 200, response.text
        return response.json()
    state = event(action='start_custom', dish_title='חצילים בטחינה', assistant_provider='rules')
    saved = snapshot('חצילים בטחינה', '', ['2 חצילים', 'ממרח חמניות'],
                     ['הכן את הקערה למתכון האישי.', 'ערבב והגש.'], 'pasted')
    event(action='attach_recipe', journey_id=state['id'], expected_revision=state['revision'], recipe_snapshot=saved.model_dump())
    state = event(action='start_custom', dish_title='חצילים בטחינה', allergies=['טחינה'], assistant_provider='rules')
    assert state['recipe_snapshot']['id'] == saved.id
    assert state['custom_steps'][0]['instruction'] == saved.steps[0].text
