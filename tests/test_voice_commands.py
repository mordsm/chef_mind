import pytest
from app.chef_assistant import answer_question
from app.coach import RECIPES, CoachCommand, JourneyState, apply_command
from app.config import Settings
from app.knowledge import DomainError
from app.provider import ProviderMonitor
from app.recipe_import import snapshot
from app.voice_intents import route_intent


def prepared():
    state = apply_command(None, CoachCommand(action='start_custom', dish_title='סלט לבדיקה'))
    recipe = snapshot('סלט לבדיקה', '', ['2 כפיות מלח', '3 כפות שמן זית', 'פפריקה לפי הטעם'],
                      ['ערבב את הירקות.', 'הוסף את המלח והשמן.', 'ערבב והגש.'], 'pasted')
    return apply_command(state, CoachCommand(action='attach_recipe', recipe_snapshot=recipe, expected_revision=state['revision']))


def voice(state, text, **kwargs):
    return apply_command(state, CoachCommand(action='voice', message=text, expected_revision=state['revision'], **kwargs))


def test_requested_information_is_local_source_bound_and_preserves_confirmation():
    state = voice(prepared(), '', voice_signal='guidance_read')
    state['context']['tips'] = [{
        'title': 'בדיקה', 'text': 'חתוך לחתיכות בגודל דומה.', 'source': 'מקור בדיקה | עמוד 12',
        'step_keywords': ['ערבב'], 'practical': True, 'source_ids': ['reviewed-test'],
    }]
    state['voice_preferences'] = {'tips': 'quiet'}
    for message, intent in [('הצג מרכיבים', 'LIST_INGREDIENTS'), ('ידע שנבדק', 'REVIEWED_KNOWLEDGE'), ('תן לי טיפ', 'REQUESTED_TIP')]:
        state = voice(state, message)
        assert state['voice_reply']['intent'] == intent
        assert state['voice_reply']['route'] == 'local'
        assert state['current_step'] == 0 and not state['completed_step_ids']
        if intent != 'LIST_INGREDIENTS':
            assert state['voice_reply']['source'] == 'מקור בדיקה | עמוד 12'
            assert state['voice_reply']['text'] == state['context']['tips'][0]['text']
    assert voice(state, 'כן')['current_step'] == 1


def test_requested_information_reports_missing_and_tip_step_mismatch():
    state = prepared()
    state['context']['tips'] = []
    assert 'אין כרגע' in voice(state, 'ידע שנבדק')['voice_reply']['text']
    state['context']['tips'] = [{
        'title': 'בדיקה', 'text': 'מידע על צלייה', 'source': 'מקור בדיקה', 'step_keywords': ['צלייה'],
        'practical': True, 'source_ids': ['reviewed-test'],
    }]
    for question in ('טיפים', 'ידע שנבדק'):
        result = voice(state, question)['voice_reply']
        assert 'אין כרגע' in result['text'] and not result['source']


def test_requested_tips_do_not_repeat_during_same_recipe():
    state = prepared()
    state['context']['tips'] = [
        {'title': title, 'text': text, 'source': 'מקור בדיקה', 'step_keywords': ['ערבב'],
         'practical': True, 'source_ids': ['reviewed-test']}
        for title, text in [('ראשון', 'טיפ ראשון.'), ('שני', 'טיפ שני.')]
    ]
    first = voice(state, 'תן לי טיפ')
    second = voice(first, 'תן לי טיפ')
    assert first['voice_reply']['text'] == 'טיפ ראשון.'
    assert second['voice_reply']['text'] == 'טיפ שני.'
    assert 'אין כרגע' in voice(second, 'תן לי טיפ')['voice_reply']['text']


def test_personal_tip_is_available_for_its_step_and_labeled_unreviewed():
    state = prepared()
    state['context']['tips'] = []
    state = apply_command(state, CoachCommand(action='record_change', change_kind='personal_tip',
                          change_after='להשתמש בקערה רחבה', expected_revision=state['revision']))
    state['context']['tips'] = []
    state = voice(state, 'תני לי טיפ')
    assert 'טיפ אישי שרשמת, שלא נבדק' in state['voice_reply']['text']
    assert 'להשתמש בקערה רחבה' in state['voice_reply']['text']
    assert 'אין כרגע' in voice(state, 'תני לי טיפ')['voice_reply']['text']


def test_question_channel_routes_cooking_commands_without_model():
    state = prepared()
    for message, intent in [('רכיבים', 'LIST_INGREDIENTS'), ('השלב הבא', 'NEXT_STEP')]:
        command = CoachCommand(action='ask', message=message, expected_revision=state['revision'],
                               assistant_provider='openai', allow_external_assistant=True)
        state = apply_command(state, command)
        settings = Settings(_env_file=None)
        state = answer_question(state, command, settings, ProviderMonitor(settings), 'test')
        assert state['voice_reply']['intent'] == intent
        assert state['voice_reply']['route'] == 'local'
        assert state['assistant_reply'] == {}
    assert state['current_step'] == 1 and len(state['completed_step_ids']) == 1


def test_why_question_uses_prepared_text_or_reports_missing_without_model(monkeypatch):
    state = prepared()
    settings = Settings(_env_file=None)
    monitor = ProviderMonitor(settings)
    calls = []
    monkeypatch.setattr('app.chef_assistant.local_answer', lambda *args: calls.append(args) or 'unexpected')
    command = CoachCommand(action='ask', message='למה', expected_revision=state['revision'], assistant_provider='local')
    state = answer_question(apply_command(state, command), command, settings, monitor, 'owner')
    assert state['voice_reply']['route'] == 'local'
    assert 'אין עדיין הסבר מוכן' in state['voice_reply']['text']
    assert not calls and state['current_step'] == 0
    state['recipe_snapshot']['steps'][0]['why'] = 'כדי לפזר את התיבול.'
    command = command.model_copy(update={'expected_revision': state['revision']})
    state = answer_question(apply_command(state, command), command, settings, monitor, 'owner')
    assert state['voice_reply']['text'] == 'כדי לפזר את התיבול.'
    assert not calls
    empty = apply_command(None, CoachCommand(action='start_custom', dish_title='מנה לא מוכרת לבדיקה'))
    result = voice(empty, 'למה?')
    assert result['voice_reply']['route'] == 'local'
    assert 'אין עדיין הסבר' in result['voice_reply']['text']


@pytest.mark.parametrize('text,intent', [('רכיבים', 'LIST_INGREDIENTS'), ('מה צריך למנה?', 'LIST_INGREDIENTS'),
                                      ('השף, הבא!', 'NEXT_STEP'), ('כן, סיימתי', 'CONFIRM_DONE'),
                                      ('חזרי אחורה', 'PREVIOUS_STEP'), ('תעברי הלאה', 'SKIP_STEP'),
                                      ('עצור', 'STOP_SPEECH'), ('מה הכמות של הפפריקה?', 'INGREDIENT_QUANTITY')])
def test_hebrew_variants(text, intent):
    assert route_intent(text)['intent'] == intent


def test_quantities_are_source_bound_and_missing_amounts_not_invented():
    state = prepared()
    assert '2 כפיות מלח' in voice(state, 'כמה מלח')['voice_reply']['text']
    assert 'לא מגדיר' in voice(state, 'כמה מלח עכשיו')['voice_reply']['text']
    assert 'לא צוינה כמות' in voice(state, 'כמה פפריקה')['voice_reply']['text']
    assert 'כמה נשאר' in voice(state, 'כמה שמן נשאר')['voice_reply']['text']
    assert 'לא מצאתי' in voice(state, 'כמה חמאה')['voice_reply']['text']
    state['recipe_snapshot']['steps'][0]['ingredient_amounts'] = [{'ingredient': 'מלח', 'quantity': '1', 'unit': 'כפית'}]
    assert '1 כפית מלח' in voice(state, 'כמה מלח עכשיו')['voice_reply']['text']


def test_confirmation_navigation_skip_and_no_false_completion():
    state = prepared()
    assert not voice(state, 'כן')['completed_step_ids']
    state = voice(state, '', voice_signal='guidance_read')
    assert not state['completed_step_ids'] and 'סיימת' in state['voice_reply']['text']
    state = voice(state, 'לא')
    assert state['current_step'] == 0
    state = voice(state, 'כן סיימתי')
    assert state['current_step'] == 1 and len(state['completed_step_ids']) == 1
    assert 'הוסף' in voice(state, 'שוב')['voice_reply']['text']
    state = voice(state, 'איפה אנחנו')
    state = voice(state, 'חזרי אחורה')
    assert state['current_step'] == 0 and len(state['completed_step_ids']) == 1
    assert state['voice_navigation']['last_spoken_step_id'] == state['custom_steps'][0]['id']
    state = voice(state, 'הבא')
    assert state['current_step'] == 1 and len(state['completed_step_ids']) == 1
    state = voice(state, 'דלגי')
    assert state['current_step'] == 2 and state['skipped_step_ids'] == [state['custom_steps'][1]['id']]
    state = voice(state, 'הבא')
    assert state['skipped_step_ids'][0] not in state['completed_step_ids']
    assert len(state['completed_step_ids']) == 2
    assert 'אין עדיין שלבים' in voice(state, 'איפה אנחנו')['voice_reply']['text']
    JourneyState.model_validate(state)


@pytest.mark.parametrize('phrase', ['השלב הקודם', 'חזרי לשלב הקודם', 'שלב קודם'])
def test_previous_step_selects_and_preserves_completed_history(phrase):
    state = voice(prepared(), 'הבא')
    completed = list(state['completed_step_ids'])
    state = voice(state, phrase)
    assert state['current_step'] == 0
    assert state['completed_step_ids'] == completed
    assert state['custom_steps'][0]['instruction'] in state['voice_reply']['text']
    assert not state['voice_navigation'].get('pending_confirmation')
    assert voice(state, 'כן')['completed_step_ids'] == completed


def test_previous_step_can_revisit_finished_steps_without_erasing_history():
    state = prepared()
    for _ in range(3):
        state = voice(state, 'הבא')
    completed = list(state['completed_step_ids'])
    assert len(completed) == 3
    state = voice(state, 'השלב הקודם')
    assert state['current_step'] == 2
    state = voice(state, 'חזרי לשלב הקודם')
    assert state['current_step'] == 1
    state = voice(state, 'דלגי')
    assert state['current_step'] == 1 and not state['skipped_step_ids']
    state = voice(state, 'הבא')
    assert state['current_step'] == 2 and state['completed_step_ids'] == completed
    state = voice(state, 'הבא')
    assert state['current_step'] == 3 and state['completed_step_ids'] == completed
    JourneyState.model_validate(state)


def test_local_pause_resume_and_step_quantities():
    state = prepared()
    state['recipe_snapshot']['steps'][0]['ingredient_amounts'] = [
        {'ingredient': 'מלח', 'quantity': '1', 'unit': 'כפית'}]
    state = voice(state, 'כמויות')
    assert state['voice_reply']['route'] == 'local'
    assert '1 כפית מלח' in state['voice_reply']['text']
    state = voice(state, 'השהיה')
    assert state['status'] == 'paused' and not state['completed_step_ids']
    state = voice(state, 'השהיה')
    assert 'כבר מושהה' in state['voice_reply']['text']
    state = voice(state, 'המשך')
    assert state['status'] == 'active' and state['current_step'] == 0
    state = voice(state, 'המשך')
    assert 'כבר פעיל' in state['voice_reply']['text']
    assert not state['completed_step_ids']
    assert route_intent('חזרי')['intent'] == 'REPEAT_STEP'
    assert route_intent('איפה אני')['intent'] == 'CURRENT_STEP'


def test_prepared_why_and_how_are_local_and_survive_state_validation():
    state = prepared()
    step = state['recipe_snapshot']['steps'][0]
    step['why'] = 'כדי לפזר את התיבול באופן אחיד.'
    step['how'] = 'ערבב בעדינות בעזרת כף.'
    state = JourneyState.model_validate(state).model_dump()
    for question, expected in [('למה', step['why']), ('איך', step['how'])]:
        state = voice(state, question)
        assert state['voice_reply']['text'] == expected
        assert state['voice_reply']['route'] == 'local'
        assert state['current_step'] == 0 and not state['completed_step_ids']
    state['recipe_snapshot']['steps'][0]['how'] = ''
    result = voice(state, 'איך')
    assert result['voice_reply']['route'] == 'local'
    assert 'אין עדיין הסבר' in result['voice_reply']['text']


def test_temporary_detail_requests_preserve_level_and_original_instruction():
    state = prepared()
    state['recipe_snapshot']['steps'][0]['how'] = 'ערבב בעדינות.'
    state = voice(state, 'רמת מנוסה')
    original = state['custom_steps'][0]['instruction']
    expanded = voice(state, 'תפרטי')
    assert original in expanded['voice_reply']['text'] and 'ערבב בעדינות' in expanded['voice_reply']['text']
    brief = voice(expanded, 'בקצרה')
    assert original in brief['voice_reply']['text'] and 'אין גרסה מקוצרת' in brief['voice_reply']['text']
    assert brief['voice_preferences']['guidance_level'] == 'experienced'
    assert brief['current_step'] == 0 and not brief['completed_step_ids']


def test_advancing_reads_level_detail_without_removing_instruction():
    state = prepared()
    state['recipe_snapshot']['steps'][1]['guidance_beginner'] = 'הוסף את המלח בהדרגה.'
    state['recipe_snapshot']['steps'][1]['guidance_intermediate'] = 'הוסף בהדרגה.'
    original = state['custom_steps'][1]['instruction']
    for phrase, expected in [('רמת מתחיל', 'הוסף את המלח בהדרגה.'),
                             ('רמת ביניים', 'הוסף בהדרגה.'), ('רמת מנוסה', '')]:
        selected = voice(state, phrase)
        advanced = voice(selected, 'הבא')
        assert original in advanced['voice_reply']['text']
        if expected:
            assert expected in advanced['voice_reply']['text']
        else:
            assert 'הוסף בהדרגה.' not in advanced['voice_reply']['text']
        assert advanced['current_step'] == 1 and len(advanced['completed_step_ids']) == 1


def test_guidance_preference_preserves_progress_and_confirmation():
    state = voice(prepared(), '', voice_signal='guidance_read')
    for phrase, level in [('רמת מתחיל', 'beginner'), ('רמת מנוסה', 'experienced'), ('רמת ביניים', 'intermediate')]:
        state = voice(state, phrase)
        assert state['voice_preferences']['guidance_level'] == level
        assert state['current_step'] == 0 and not state['completed_step_ids']
        state = JourneyState.model_validate(state).model_dump()
    assert voice(state, 'כן')['current_step'] == 1


def test_initial_guidance_preference_is_optional_and_validated():
    for action in ('start', 'start_custom'):
        state = apply_command(None, CoachCommand(action=action, dish_title='סלט', guidance_level='beginner'))
        assert state['voice_preferences']['guidance_level'] == 'beginner'
        assert state['current_step'] == 0 and not state['completed_step_ids']
    assert not apply_command(None, CoachCommand(action='start_custom', dish_title='סלט'))['voice_preferences']
    with pytest.raises(ValueError):
        CoachCommand(action='start', guidance_level='other')


def test_reported_recipe_changes_are_recorded_without_changing_original():
    state = prepared()
    original = state['recipe_snapshot']
    first_id = state['custom_steps'][0]['id']
    state = apply_command(state, CoachCommand(action='edit_step', step_id=first_id,
                          step_title='עריכה', step_instruction='ערבב בעדינות', expected_revision=state['revision']))
    assert state['cooking_changes'][-1]['kind'] == 'edit_step'
    assert state['cooking_changes'][-1]['before'][0]['instruction'] != state['cooking_changes'][-1]['after'][0]['instruction']
    assert state['recipe_snapshot'] == original
    state = voice(state, 'דלגי')
    assert state['cooking_changes'][-1]['kind'] == 'skip_step'
    assert first_id in state['cooking_changes'][-1]['after']
    state = JourneyState.model_validate(state).model_dump()
    assert len(state['cooking_changes']) == 2


def test_explicit_change_report_is_private_to_session_and_bounded():
    state = prepared()
    original = state['recipe_snapshot']
    command = CoachCommand(action='record_change', change_kind='quantity', change_before='2 כפיות מלח',
                           change_after='כפית אחת', expected_revision=state['revision'])
    state = apply_command(state, command)
    assert state['cooking_changes'][-1]['before'] == '2 כפיות מלח'
    assert state['cooking_changes'][-1]['after'] == 'כפית אחת'
    assert state['recipe_snapshot'] == original
    state = JourneyState.model_validate(state).model_dump()
    state['cooking_changes'] = state['cooking_changes'] * 100
    with pytest.raises(DomainError, match='change log is full'):
        apply_command(state, command.model_copy(update={'expected_revision': state['revision']}))
    assert state['recipe_snapshot'] == original and len(state['cooking_changes']) == 100


def test_change_review_requires_finished_recipe_and_does_not_publish():
    state = prepared()
    state = apply_command(state, CoachCommand(action='record_change', change_kind='quantity',
                          change_after='3 עגבניות', expected_revision=state['revision']))
    review = {'action': 'review_changes', 'change_decisions': [{'index': 0, 'disposition': 'shared_proposal'}]}
    with pytest.raises(DomainError):
        apply_command(state, CoachCommand(**review, expected_revision=state['revision']))
    state = apply_command(state, CoachCommand(action='finish', expected_revision=state['revision']))
    original = state['recipe_snapshot']
    state = apply_command(state, CoachCommand(**review, expected_revision=state['revision']))
    assert state['cooking_changes'][0]['disposition'] == 'shared_proposal'
    assert state['recipe_snapshot'] == original
    assert 'אינן משנות' in state['messages'][-1]['text']
    invalid = {'action': 'review_changes', 'change_decisions': [{'index': 1, 'disposition': 'personal'}]}
    with pytest.raises(DomainError):
        apply_command(state, CoachCommand(**invalid, expected_revision=state['revision']))


def test_weak_audio_stale_confirmation_and_safety_hold():
    state = voice(prepared(), '', voice_signal='guidance_read')
    assert voice(state, 'כן', voice_confidence=.2)['completed_step_ids'] == []
    state['revision'] += 1
    assert 'אין בקשת מעבר' in voice(state, 'כן')['voice_reply']['text']
    state['safety_hold'] = True
    with pytest.raises(DomainError):
        voice(state, 'דלגי')
    with pytest.raises(DomainError):
        voice(state, 'שלב הבא')
    assert route_intent('עצור את הטיימר')['intent'] == 'TIMER_CANCEL'
    assert route_intent('מחקי את המתכון')['intent'] == 'CLARIFY'


def test_only_free_questions_use_model(monkeypatch):
    settings = Settings(_env_file=None)
    monitor = ProviderMonitor(settings)
    calls = []
    monkeypatch.setattr('app.chef_assistant.local_answer', lambda *args: calls.append(args) or 'תשובה עם הקשר.')
    state = prepared()
    for text in ['רכיבים', 'כמה מלח', 'הבא']:
        command = CoachCommand(action='voice', message=text, expected_revision=state['revision'], assistant_provider='local')
        state = apply_command(state, command)
        answer_question(state, command, settings, monitor, 'owner')
    assert calls == []
    command = CoachCommand(action='voice', message='במה אפשר להחליף את הפפריקה?', expected_revision=state['revision'], assistant_provider='local')
    state = apply_command(state, command)
    answer_question(state, command, settings, monitor, 'owner')
    assert len(calls) == 1 and state['voice_reply']['text'] == 'תשובה עם הקשר.'
    assert state['voice_metrics']['local'] == 3 and state['voice_metrics']['llm'] == 1
    assert state['model_usage'] == {'local:free_question': 1}


def test_voice_state_persists_and_revision_conflict_is_rejected(env):
    client, headers = env['client'], env['headers']
    state = client.post('/v1/coach/events', headers=headers, json={'action': 'start_custom', 'dish_title': 'סלט'}).json()
    recipe = prepared()['recipe_snapshot']
    state = client.post('/v1/coach/events', headers=headers, json={'action': 'attach_recipe', 'recipe_snapshot': recipe, 'journey_id': state['id'], 'expected_revision': state['revision']}).json()
    body = {'action': 'voice', 'voice_signal': 'guidance_read', 'journey_id': state['id'], 'expected_revision': state['revision']}
    response = client.post('/v1/coach/events', headers=headers, json=body)
    assert response.status_code == 200, response.text
    restored = client.get('/v1/coach/current', headers=headers).json()['journey']
    assert restored['voice_navigation']['pending_confirmation']
    assert client.post('/v1/coach/events', headers=headers, json=body).status_code == 409


def test_spoken_completion_chain_and_retry_without_clicking():
    state = voice(prepared(), '', voice_signal='guidance_read')
    state = voice(state, 'לא')
    assert state['current_step'] == 0 and not state['completed_step_ids']
    state = voice(state, 'ביצעתי', voice_confidence=.2)
    assert state['voice_reply']['intent'] == 'CLARIFY'
    assert not state['completed_step_ids']
    state = voice(state, 'כן ביצעתי')
    assert state['current_step'] == 1 and len(state['completed_step_ids']) == 1
    state = voice(state, 'כמה זמן נשאר')
    state = voice(state, 'עשיתי')
    assert state['current_step'] == 2 and len(state['completed_step_ids']) == 2
    state = voice(state, 'סיימתי את השלב')
    assert len(state['completed_step_ids']) == 3
    assert not state['voice_navigation'].get('pending_confirmation')
    JourneyState.model_validate(state)


def test_next_advances_immediately_without_a_confirmation_question():
    state = prepared()
    for index, text in enumerate(('השלב הבא', 'שלב הבא', 'הבא'), 1):
        state = voice(state, text)
        assert len(state['completed_step_ids']) == index
        assert '?' not in state['voice_reply']['text']
        assert state['voice_reply']['intent'] == 'NEXT_STEP'
    assert not state['voice_navigation'].get('pending_confirmation')
    assert len(voice(state, 'הבא')['completed_step_ids']) == 3


def test_next_preserves_required_execution_checks():
    state = apply_command(None, CoachCommand(action='start', recipe_id=next(iter(RECIPES))))
    assert not state['stage_valid']
    changed = voice(state, 'שלב הבא')
    assert changed['current_step'] == state['current_step']
    assert not changed['stage_valid']
    assert 'לפני שמתקדמים' in changed['voice_reply']['text']


def test_prepared_multi_action_explanations_are_local_and_keep_missing_explicit():
    from app.recipe_import import RecipeActionExplanation

    state = apply_command(None, CoachCommand(action='start_custom', dish_title='סלט'))
    recipe = snapshot('סלט', '', ['בצל'], ['חתוך וערבב.'], 'pasted')
    recipe.steps[0].action_explanations = [
        RecipeActionExplanation(action='חיתוך', why='כדי לחלק למנות', how='חתוך על קרש יציב'),
        RecipeActionExplanation(action='ערבוב', why='כדי לאחד', how=''),
    ]
    state = apply_command(state, CoachCommand(action='attach_recipe', recipe_snapshot=recipe,
                                               expected_revision=state['revision']))
    why = voice(state, 'למה')
    assert why['voice_reply']['route'] == 'local'
    assert 'כדי לחלק למנות' in why['voice_reply']['text'] and 'כדי לאחד' in why['voice_reply']['text']
    how = voice(why, 'איך')
    assert how['voice_reply']['route'] == 'local'
    assert 'חתוך על קרש יציב' in how['voice_reply']['text'] and 'אין עדיין הסבר מוכן' in how['voice_reply']['text']
    assert how['current_step'] == 0 and not how['completed_step_ids']
    expanded = voice(how, 'תפרטי')
    assert expanded['voice_reply']['route'] == 'local'
    assert 'חתוך על קרש יציב' in expanded['voice_reply']['text']
    assert 'אין עדיין הסבר מוכן' in expanded['voice_reply']['text']
    assert expanded['current_step'] == 0 and not expanded['completed_step_ids']


def test_unverified_source_proposals_are_labeled_when_spoken():
    state = prepared()
    step = state['recipe_snapshot']['steps'][0]
    provenance = {'source_id': 'source', 'revision_id': 'revision', 'knowledge_id': 'unit',
                  'content_hash': 'a' * 64, 'status': 'UNVERIFIED_PROPOSAL'}
    step.update(why='הסבר מוצע', how='דרך מוצעת', why_provenance=provenance, how_provenance=provenance)
    for message in ('למה', 'איך', 'תפרטי'):
        reply = voice(state, message)['voice_reply']['text']
        assert 'הצעה אישית שלא אומתה' in reply
