import json
from types import SimpleNamespace
from unittest.mock import Mock, patch

from app.coach import CoachCommand, JourneyState, apply_command
from app.dish_recognition import recognize_dish
from app.method_policy import effective_policy, recommendations


def test_one_local_request_and_no_retry():
    monitor=Mock();monitor.reserve.return_value=True
    settings=SimpleNamespace(dish_model_provider='local',dish_local_model='test-local',model_timeout_seconds=2)
    facts={'family': 'meat','protein': 'chicken','method': 'grill_direct','goal': 'brown','equipment': 'grill','main_ingredient': 'עוף'}
    connection=Mock();connection.getresponse.return_value.status=200
    connection.getresponse.return_value.read.return_value=json.dumps({'message':{'content':json.dumps(facts)}}).encode()
    with patch('app.dish_recognition.HTTPConnection',return_value=connection):
        result=recognize_dish(settings,'עוף בגריל',[],monitor,'guest')
    assert result['facts']==facts
    assert connection.request.call_count==1
    connection.request.side_effect=TimeoutError()
    with patch('app.dish_recognition.HTTPConnection',return_value=connection):
        assert recognize_dish(settings,'עוף בגריל',[],monitor,'guest')['status']=='unavailable'
    assert connection.request.call_count==2


def test_grilled_chicken_does_not_offer_sauce_or_repeat_known_ingredient():
    state=apply_command(None,CoachCommand(action='start_custom',dish_title='עוף בגריל'),1000)
    assert state['method']=='גריל ישיר'
    assert state['intake_facts']['protein']=='chicken'
    assert state['intake_facts']['equipment']=='grill'
    assert 'sauce' not in state['intake_guidance']['goal_choices']
    assert not state['intake_guidance']['main_ingredient_needed']
    assert 'לגריל' in state['intake_guidance']['guidance'] or 'בגריל' in state['intake_guidance']['guidance']
    JourneyState.model_validate(state)


def test_recognition_is_persisted_and_explicit_method_wins():
    recognition={'status':'recognized','provider':'local','facts':{'family': 'meat','protein': 'chicken','method': 'boil_simmer','goal': 'sauce','equipment': 'pot','main_ingredient': 'עוף'}}
    state=apply_command(None,CoachCommand(action='start_custom',dish_title='עוף בגריל'),1000,recognition=recognition)
    assert state['dish_identity']['status']=='recognized'
    assert state['method']=='גריל ישיר'
    assert state['intake_facts']['goal']=='brown'


def test_all_actions_have_valid_structured_defaults():
    from datetime import UTC, datetime

    from app.action_log import ReportInput, configuration, validated_document
    config=configuration()
    assert len(config['actions'])==13
    for action in config['actions']:
        parameters={field['id']:field['default'] for field in action['fields']}
        if action['id']=='measure':
            parameters['temperature']=50
        document=validated_document(ReportInput(action_type=action['id'],config_version=config['version'],
            parameters=parameters,started_at=datetime.now(UTC)))
        assert bool(document['scheduled_end_at'])==action['auto_timer']


def test_cholent_names_are_recognized_without_a_model_or_saved_recipe():
    policy = effective_policy()['policy']
    for title in ('טשולנט', 'צולנט', 'חמין', 'Cholent', 'chulent', 'טשולנט צמחוני'):
        options = recommendations(title, [], policy)
        assert options['profile_id'] == 'soup'
        assert {item['id'] for item in options['allowed']} == {'boil_simmer', 'braise'}
    state = apply_command(None, CoachCommand(action='start_custom', dish_title='טשולנט'), 1000)
    assert state['context']['identified']
    assert state['intake_guidance']['family'] == 'soup'
    assert not state['ingredients'] and not state['custom_steps'] and not state['recipe_snapshot']
    assert not state['intake_facts']['protein']
    assert state['measured_temperature'] is None
    JourneyState.model_validate(state)


def test_cholent_options_match_for_guest_and_account(env):
    client = env['client']
    body = {'dish_title': 'טשולנט', 'ingredients': []}
    public = client.post('/v1/coach/method-policy/options', json=body)
    private = client.post('/v1/coach/method-policy/my-options', headers=env['headers'], json=body)
    assert public.status_code == private.status_code == 200
    assert public.json()['profile_id'] == private.json()['profile_id'] == 'soup'
    assert public.json()['allowed'] == private.json()['allowed']
