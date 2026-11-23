import json

import pytest
from app.coach import CoachCommand, JourneyState, apply_command
from app.knowledge import DomainError
from app.recipe_import import RecipeImport, allowed_url, from_html, import_recipe


def test_recipe_json_ld_sections_preserve_original_steps_and_source():
    data={'@graph':[{'@type':['Recipe'],'name':'עוף בגריל','recipeIngredient':['500 גרם עוף'],
        'recipeInstructions':[{'@type':'HowToSection','itemListElement':[
            {'@type':'HowToStep','text':'צולים בגריל ומסובבים לפי ההשחמה.'},
            {'@type':'HowToStep','text':'בודקים את מרכז הנתח במדחום.'}]}]}]}
    recipe=from_html('<script type="application/ld+json">'+json.dumps(data)+'</script>','https://www.mako.co.il/food/example')
    assert len(recipe.steps)==2
    assert recipe.steps[0].action_type=='grill'
    assert recipe.ingredients==['500 גרם עוף']
    state=apply_command(None,CoachCommand(action='start_custom',dish_title='עוף בגריל'),1000)
    state=apply_command(state,CoachCommand(action='attach_recipe',expected_revision=state['revision'],recipe_snapshot=recipe),1001)
    JourneyState.model_validate(state)
    assert state['custom_steps'][0]['instruction']==recipe.steps[0].text
    assert state['recipe_snapshot']['url']==recipe.url
    assert state['completed_step_ids']==[]
    assert state['intake_guidance']['recipe_status']=='imported'
    assert not state['intake_guidance']['recipe_requested']


def test_pasted_recipe_is_explicit_reference_not_inferred_parameters():
    recipe=import_recipe(RecipeImport(title='אפייה',text='אופים לפי המתכון.\nבודקים את התוצאה.'))
    assert recipe.acquisition=='pasted'
    assert recipe.steps[0].action_type=='bake'
    assert len(recipe.steps)==2
    assert recipe.ingredients==[]
    same=import_recipe(RecipeImport(title='אפייה',text='אופים לפי המתכון.\nבודקים את התוצאה.'))
    assert same.id==recipe.id and same.steps[0].id==recipe.steps[0].id


def test_replacing_fish_recipe_resets_old_details_and_keeps_patties_safety():
    state=apply_command(None,CoachCommand(action='start_custom',dish_title='נסיכת הנילוס'),1000)
    state['intake_facts'].update(cut='פילה בעובי 3 סמ',quantity='500 גרם',equipment='pot')
    state['measured_temperature']=63
    recipe=import_recipe(RecipeImport(title='קציצות נסיכת הנילוס',text='מערבבים דג טחון עם פטרוזיליה.\nיוצרים קציצות.'))
    state=apply_command(state,CoachCommand(action='attach_recipe',expected_revision=state['revision'],recipe_snapshot=recipe),1001)
    JourneyState.model_validate(state)
    assert state['dish_title']==recipe.title
    assert state['intake_facts']['cut']==''
    assert state['measured_temperature'] is None
    assert state['custom_steps'][0]['instruction']==recipe.steps[0].text
    protocol=state['station_protocol']
    assert '70–80' not in protocol['blocks'][1]['text']
    assert protocol['current_action']['kind']=='safety'
    assert 'קציצות' in protocol['current_action']['text']


def test_instruction_in_howto_step_name_when_text_is_null():
    data={'@type':'Recipe','name':'אפייה','recipeInstructions':[{'@type':'HowToStep','name':'אופים בתנור.','text':None}]}
    recipe=from_html('<script type="application/ld+json">'+json.dumps(data)+'</script>','https://imaot.co.il/Book/Page/example')
    assert recipe.steps[0].text=='אופים בתנור.'


@pytest.mark.parametrize('url',['http://127.0.0.1:8800','https://127.0.0.1','https://evil.example','https://www.mako.co.il.evil.example','https://user@www.mako.co.il/','https://www.mako.co.il:8080/'])
def test_import_rejects_unapproved_destinations(url):
    with pytest.raises(DomainError):allowed_url(url)


def test_article_without_recipe_is_not_invented_into_a_recipe():
    with pytest.raises(DomainError):from_html('<p>Article only</p>','https://www.mako.co.il/example')


def test_supported_sites_accept_copied_and_legacy_links():
    for host in ('mako.co.il', 'www.hashulchan.co.il', '10dakot.co.il', 'www.10dakot.co.il', 'foody.co.il', 'www.foody.co.il'):
        assert allowed_url('  http://' + host + '/recipe?a=1  ') == 'https://' + host + '/recipe?a=1'
        assert allowed_url(host + '/recipe') == 'https://' + host + '/recipe'


def test_pasted_publisher_headings_preserve_amounts_and_decimal_numbers():
    for heading in ('המרכיבים', 'החומרים', 'המצרכים', 'רכיבים'):
        recipe = import_recipe(RecipeImport(mode='text', text=heading + ':\n1.5 כוסות קמח\n1/2 כוס מים\n½ כפית מלח\n2 ביצים\nאופן ההכנה:\n1. מערבבים בקערה.\n2. מעבירים לתבנית.'))
        assert recipe.ingredients == ['1.5 כוסות קמח', '1/2 כוס מים', '½ כפית מלח', '2 ביצים']
        assert [step.text for step in recipe.steps] == ['מערבבים בקערה.', 'מעבירים לתבנית.']
    with pytest.raises(DomainError) as error:
        import_recipe(RecipeImport(mode='text', text='המרכיבים\n2 ביצים'))
    assert 'רכיבים בלבד' in error.value.message


def test_mako_visible_numbered_steps_and_combined_ingredients_are_preserved():
    data = {'@type': 'Recipe', 'name': 'מתכון בדיקה',
            'recipeIngredient': ['2 ביצים<br>100 גרם קמח<br>כף שמן'],
            'recipeInstructions': [{'@type': 'HowToStep', 'text': 'מערבבים בקערה.'}]}
    html = '<script type="application/ld+json">' + json.dumps(data) + '</script>'
    for number, text in enumerate(('מערבבים בקערה.', 'מעבירים לתבנית.', 'בודקים לפני ההגשה.'), 1):
        html += f'<div class="numberingTypeElement"><small class="numberIndicator">{number:02}</small><p><span>{text}</span></p></div>'
    recipe = from_html(html, 'https://www.mako.co.il/food-recipes/test')
    assert recipe.ingredients == ['2 ביצים', '100 גרם קמח', 'כף שמן']
    assert [step.text for step in recipe.steps] == ['מערבבים בקערה.', 'מעבירים לתבנית.', 'בודקים לפני ההגשה.']


def test_access_blocks_and_external_redirects_do_not_claim_site_unsupported(monkeypatch):
    import httpx
    original = httpx.Client
    for status, headers in [(403, {}), (429, {}), (302, {'location': 'https://validate.perfdrive.com/?private=challenge'}),
                            (302, {'location': 'https://127.0.0.1/internal'}), (302, {'location': 'https://evil.example/'})]:
        requests = []
        def respond(request, requests=requests, status=status, headers=headers):
            requests.append(str(request.url))
            return httpx.Response(status, headers=headers)
        transport = httpx.MockTransport(respond)
        monkeypatch.setattr(httpx, 'Client', lambda _transport=transport, **kwargs: original(transport=_transport, **kwargs))
        with pytest.raises(DomainError) as error:
            import_recipe(RecipeImport(url='https://www.mako.co.il/food-recipes/test', mode='url'))
        assert error.value.code == 'RECIPE_ACCESS_BLOCKED'
        assert 'אתר המתכון מוכר' in error.value.message
        assert 'private' not in error.value.message and len(requests) == 1


def test_new_sites_import_through_validated_redirect_and_appear_in_search(monkeypatch):
    import httpx
    original = httpx.Client
    data = {'@type': 'Recipe', 'name': 'בדיקה', 'recipeIngredient': ['2 ביצים'],
            'recipeInstructions': ['מערבבים בקערה.']}
    html = '<script type="application/ld+json">' + json.dumps(data) + '</script>'
    for host in ('10dakot.co.il', 'foody.co.il'):
        requests = []
        def respond(request, requests=requests, host=host):
            requests.append(str(request.url))
            if len(requests) == 1:
                return httpx.Response(301, headers={'location': 'https://www.' + host + '/recipe'})
            return httpx.Response(200, text=html)
        transport = httpx.MockTransport(respond)
        monkeypatch.setattr(httpx, 'Client', lambda _transport=transport, **kwargs: original(transport=_transport, **kwargs))
        recipe = import_recipe(RecipeImport(url='http://' + host + '/recipe', mode='url'))
        assert recipe.url == 'https://www.' + host + '/recipe'
        assert recipe.ingredients == ['2 ביצים'] and len(recipe.steps) == 1
        assert all(url.startswith('https://') for url in requests)
    state = apply_command(None, CoachCommand(action='start_custom', dish_title='סלט בדיקה'))
    links = state['intake_guidance']['recipe_search_links']
    assert any('10dakot.co.il' in link['url'] for link in links)
    assert any('foody.co.il' in link['url'] for link in links)
def test_recipe_coverage_reports_missing_without_claiming_wiki_search(env):
    from app.recipe_import import snapshot

    recipe = snapshot('בדיקה', '', ['2 ביצים'], ['מערבבים בקערה.', 'פעולה לא מוכרת.'], 'pasted')
    recipe.steps[0].why = 'כדי לאחד את החומרים.'
    recipe.steps[0].how = 'ערבב בעדינות.'
    response = env['client'].post('/v1/coach/recipe-coverage', json=recipe.model_dump())
    assert response.status_code == 200
    coverage = response.json()
    assert coverage['wiki_checked'] is False and coverage['source_search_performed'] is False
    assert coverage['gaps'] == [{'step_id': recipe.steps[1].id, 'step_number': 2,
                                 'missing': ['technique', 'why', 'how']}]


def test_recipe_coverage_reports_partial_action_explanations_without_source_claims(env):
    from app.recipe_import import RecipeActionExplanation, snapshot

    recipe = snapshot('Dish', '', ['onion'], ['Cut and stir onion.'], 'pasted')
    recipe.steps[0].action_explanations = [RecipeActionExplanation(action='Cut', why='Smaller pieces'),
                                            RecipeActionExplanation(action='Stir', how='Stir gently')]
    response = env['client'].post('/v1/coach/recipe-coverage', json=recipe.model_dump())
    assert response.status_code == 200
    result = response.json()
    assert result['action_gaps'] == [
        {'step_id': recipe.steps[0].id, 'step_number': 1, 'action': 'Cut', 'action_index': 1, 'missing': ['how']},
        {'step_id': recipe.steps[0].id, 'step_number': 1, 'action': 'Stir', 'action_index': 2, 'missing': ['why']}]
    assert not result['wiki_checked'] and not result['source_search_performed']
