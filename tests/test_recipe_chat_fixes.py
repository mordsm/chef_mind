import json
from types import SimpleNamespace

import httpx
import pytest
from app.chef_assistant import answer_question, external_answer
from app.coach import CoachCommand, JourneyState, apply_command
from app.config import Settings
from app.dish_discovery import discovery
from app.knowledge import DomainError
from app.provider import ProviderMonitor
from app.recipe_import import RecipeImport, import_recipe


def test_foodsdictionary_legacy_encoding_numbered_steps_and_visible_amounts(monkeypatch):
    recipe={'@type':'Recipe','name':'קציצות לדוגמה','recipeIngredient':['בשר מבושל'],
            'recipeInstructions':'1. מערבבים בקערה.</br>2. יוצרים קציצות.</br>3. מבשלים לפי המתכון.'}
    html='<li class="list-group-item"><bdi>בקר טחון</bdi> - <b>200</b> גרם</li><script type="application/ld+json">'+json.dumps(recipe,ensure_ascii=False)+'</script>'
    original=httpx.Client
    transport=httpx.MockTransport(lambda request:httpx.Response(200,content=html.encode('windows-1255'),headers={'content-type':'text/html; charset=windows-1255'}))
    monkeypatch.setattr(httpx,'Client',lambda **kwargs:original(transport=transport,**kwargs))
    result=import_recipe(RecipeImport(url='https://www.foodsdictionary.co.il/Recipes/3595',mode='url',text='טקסט ישן'))
    assert result.title=='קציצות לדוגמה'
    assert len(result.steps)==3
    assert result.steps[0].text=='מערבבים בקערה.'
    assert result.ingredients==['בקר טחון - 200 גרם']
    assert result.ingredient_details[0]['quantity']=='200'
    assert result.acquisition=='structured_web'


def test_ambiguous_source_requires_explicit_choice():
    with pytest.raises(DomainError) as error:
        import_recipe(RecipeImport(url='https://www.foodsdictionary.co.il/Recipes/3595',text='מערבבים.'))
    assert error.value.code=='RECIPE_SOURCE_AMBIGUOUS'


def test_book_search_uses_books_catalog():
    state=apply_command(None,CoachCommand(action='start_custom',dish_title='מנה חדשה'),1000)
    assert discovery(state)['book_search_url'].startswith('https://books.google.com/books?')


def test_recipe_replacement_resets_dish_context_and_commits_without_model(monkeypatch):
    from app.recipe_import import snapshot
    state, settings, monitor = state_and_settings()
    state['ingredients']=['בשר']
    state['cooking_memory']={'reported_problem':'המתכון הישן נשרף'}
    state['assistant_history']=[{'role':'assistant','content':'הוראה מהמנה הישנה'}]
    recipe=snapshot('קינוח יוגורט חדש','',['יוגורט','בננה'],['מערבבים בקערה.','מקררים לפי המתכון.'],'pasted')
    command=CoachCommand(action='attach_recipe',recipe_snapshot=recipe,expected_revision=state['revision'],assistant_provider='local')
    monkeypatch.setattr('app.chef_assistant.local_answer',lambda *args:pytest.fail('Recipe adoption must not wait for a model'))
    result=apply_command(state,command,1001)
    answer_question(result,command,settings,monitor,'guest')
    assert result['dish_title']==recipe.title
    assert result['ingredients']==recipe.ingredients
    assert [s['instruction'] for s in result['custom_steps']]==[s.text for s in recipe.steps]
    assert result['cooking_memory']==result['pending_problem']=={}
    assert result['assistant_history']==[]
    assert all('המתכון הישן' not in m['text'] for m in result['messages'])
    assert result['assistant_reply']=={}


def state_and_settings():
    state=apply_command(None,CoachCommand(action='start_custom',dish_title='מנה חדשה',allergies=['שומשום']),1000)
    settings=Settings(_env_file=None,openai_api_key='not-a-real-key')
    return state,settings,ProviderMonitor(settings)


def test_external_requires_explicit_consent(monkeypatch):
    monkeypatch.setattr('app.chef_assistant.external_answer',lambda *args:pytest.fail('Must not call external provider'))
    state,settings,monitor=state_and_settings()
    answer_question(state,CoachCommand(action='ask',message='איך מתקנים מרק מלוח?',assistant_provider='openai'),settings,monitor,'guest')
    assert state['assistant_reply']['status']=='consent_required'
    assert monitor.snapshot('guest')['own_calls_last_minute']==0


def test_external_receives_dish_context_and_preserves_cooking_state(monkeypatch):
    captured=[]
    monkeypatch.setattr('app.chef_assistant.external_answer',lambda settings,model,question:captured.append(question) or 'הוסף מלח בהדרגה וטעם.')
    state,settings,monitor=state_and_settings()
    before=json.dumps([state['ingredients'],state['current_step'],state['completed_step_ids'],state['allergies']])
    command=CoachCommand(action='ask',message='איך מתקנים מרק מלוח?',assistant_provider='openai',allow_external_assistant=True)
    answer_question(state,command,settings,monitor,'guest')
    payload=json.loads(captured[0])
    assert payload['question']==command.message
    assert payload['dish']==state['dish_title']
    assert payload['allergies']==state['allergies']
    answer_question(state,command,settings,monitor,'guest')
    assert json.loads(captured[1])['conversation'][-1]['content']==state['assistant_reply']['text']
    assert state['assistant_reply']['status']=='answered'
    assert json.dumps([state['ingredients'],state['current_step'],state['completed_step_ids'],state['allergies']])==before
    JourneyState.model_validate(state)


def test_sdk_payload_excludes_automatic_private_context(monkeypatch):
    captured=[]
    class Client:
        def __init__(self,**kwargs):self.responses=self
        def __enter__(self):return self
        def __exit__(self,*args):return False
        def create(self,**kwargs):captured.append(kwargs);return SimpleNamespace(status='completed',output_text='תשובה')
    monkeypatch.setattr('openai.OpenAI',Client)
    settings=Settings(_env_file=None,openai_api_key='not-a-real-key')
    assert external_answer(settings,'configured-model','שאלה בלבד')=='תשובה'
    assert captured[0]['input'][1]=={'role':'user','content':'שאלה בלבד'}
    assert captured[0]['store'] is False


def test_local_failure_is_explicit_and_switch_to_rules_clears_old_answer(monkeypatch):
    def fail(*args):raise OSError('unavailable')
    monkeypatch.setattr('app.chef_assistant.local_answer',fail)
    state,settings,monitor=state_and_settings()
    answer_question(state,CoachCommand(action='ask',message='מה עכשיו?',assistant_provider='local'),settings,monitor,'guest')
    assert state['assistant_reply']['status']=='unavailable'
    assert 'Ollama' in state['assistant_reply']['text']
    answer_question(state,CoachCommand(action='ask',message='מה עכשיו?'),settings,monitor,'guest')
    assert state['assistant_reply']=={}


def test_external_model_must_be_configured_on_server(monkeypatch):
    monkeypatch.setattr('app.chef_assistant.external_answer',lambda *args:pytest.fail('Unconfigured model'))
    state,settings,monitor=state_and_settings()
    answer_question(state,CoachCommand(action='ask',message='שאלה',assistant_provider='openai',assistant_model='not-permitted',allow_external_assistant=True),settings,monitor,'guest')
    assert state['assistant_reply']['status']=='model_not_allowed'


def test_dietary_guard_checks_model_answer_locally(monkeypatch):
    monkeypatch.setattr('app.chef_assistant.external_answer',lambda settings,model,question:'הוסף כף טחינה.')
    state,settings,monitor=state_and_settings()
    answer_question(state,CoachCommand(action='ask',message='איך מסמיכים?',assistant_provider='openai',allow_external_assistant=True),settings,monitor,'guest')
    assert state['assistant_reply']['status']=='safety_blocked'
    assert 'עצור' in state['assistant_reply']['text']


def test_preview_route_uses_selected_local_model(monkeypatch,env):
    calls=[]
    monkeypatch.setattr('app.chef_assistant.local_answer',lambda settings,model,question,state:calls.append(model) or 'תשובה מקומית לשאלה.')
    client=env['client']
    state=client.post('/v1/coach/preview',json={'command':{'action':'start_custom','dish_title':'סלט'}}).json()
    response=client.post('/v1/coach/preview',json={'state':state,'command':{'action':'ask','message':'מה ההבדל בין חיתוך לקיצוץ?',
        'assistant_provider':'local','assistant_model':'test-local:latest','expected_revision':state['revision']}})
    assert response.status_code==200,response.text
    assert response.json()['assistant_reply']['text']=='תשובה מקומית לשאלה.'
    assert calls==['test-local:latest']
