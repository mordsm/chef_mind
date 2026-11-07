import pytest
from app.coach import CoachCommand, JourneyState, apply_command
from app.knowledge import DomainError
from app.recipe_import import RecipeImport, import_recipe

TEXT='מצרכים:\n200 גרם סלק\n1 כף שמן זית\nמלח לפי הטעם\nאופן הכנה:\nחותכים את הסלק לפרוסות על קרש חיתוך.\nמסדרים בצלחת ומתבלים.'


def test_unknown_dish_requests_recipe_before_any_generic_cooking_action():
    state=apply_command(None,CoachCommand(action='start_custom',dish_title='מנה לא מוכרת XYZ'),1000)
    info=state['intake_guidance']['discovery']
    assert info['needs_recipe']
    assert 'מתכון לדוגמה' in state['station_protocol']['current_action']['text']
    assert not state['custom_steps']


def test_pasted_complete_recipe_separates_ingredients_and_preserves_unknowns():
    recipe=import_recipe(RecipeImport(title='קרפצ׳יו סלק',text=TEXT))
    assert recipe.ingredients==['200 גרם סלק','1 כף שמן זית','מלח לפי הטעם']
    assert len(recipe.steps)==2
    assert recipe.ingredient_details[0]=={'raw':'200 גרם סלק','quantity':'200','unit':'גרם','name':'סלק'}
    assert recipe.ingredient_details[2]['quantity']=='UNKNOWN'
    assert 'צלחת' in recipe.equipment
    assert recipe.review_status=='USER_REFERENCE_NOT_VALIDATED'
    other=import_recipe(RecipeImport(title=recipe.title,text=TEXT.replace('200 גרם','300 גרם')))
    assert other.source_sha256!=recipe.source_sha256
    state=apply_command(None,CoachCommand(action='start_custom',dish_title='קרפציו'),1000)
    state=apply_command(state,CoachCommand(action='attach_recipe',expected_revision=state['revision'],recipe_snapshot=recipe),1001)
    JourneyState.model_validate(state)
    assert state['ingredients']==recipe.ingredients
    assert state['station_protocol']['current_action']['kind']!='safety'
    assert not state['intake_guidance']['discovery']['needs_recipe']


def test_ingredients_without_preparation_are_not_cooking_steps():
    with pytest.raises(DomainError):
        import_recipe(RecipeImport(text='מצרכים:\n200 גרם סלק'))


def test_imported_allergen_is_checked_before_adoption():
    state=apply_command(None,CoachCommand(action='start_custom',dish_title='מנה חדשה',allergies=['שומשום']),1000)
    recipe=import_recipe(RecipeImport(title='רוטב',text='מצרכים:\n1 כף טחינה\nאופן הכנה:\nמערבבים בקערה.'))
    with pytest.raises(DomainError):
        apply_command(state,CoachCommand(action='attach_recipe',expected_revision=state['revision'],recipe_snapshot=recipe),1001)


@pytest.mark.parametrize('title',['קרפציו','קרפצ׳יו','קרפצ\'יו','carpaccio'])
def test_carpaccio_requires_variant_and_does_not_adopt_raw_recipe_as_safe(title):
    state=apply_command(None,CoachCommand(action='start_custom',dish_title=title),1000)
    assert state['station_protocol']['current_action']['kind']=='safety'
    recipe=import_recipe(RecipeImport(title=title,text='מצרכים:\n200 גרם בקר\nאופן הכנה:\nפורסים בסכין ומסדרים בצלחת.'))
    state=apply_command(state,CoachCommand(action='attach_recipe',expected_revision=state['revision'],recipe_snapshot=recipe),1001)
    assert state['station_protocol']['current_action']['kind']=='safety'
    with pytest.raises(DomainError) as error:
        apply_command(state,CoachCommand(action='complete',expected_revision=state['revision']),1002)
    assert error.value.code=='RAW_RECIPE_REVIEW_REQUIRED'


def test_recipe_drafts_are_durable_owner_scoped_and_do_not_activate_knowledge(env):
    client=env['client']
    state=client.post('/v1/coach/events',headers=env['headers'],json={'action':'start_custom','dish_title':'מנה חדשה'}).json()
    recipe=import_recipe(RecipeImport(title='קרפצ׳יו סלק',text=TEXT))
    response=client.post('/v1/coach/events',headers=env['headers'],json={
        'action':'attach_recipe','journey_id':state['id'],'expected_revision':state['revision'],
        'recipe_snapshot':recipe.model_dump()})
    assert response.status_code==200,response.text
    drafts=client.get('/v1/coach/recipe-drafts',headers=env['headers']).json()
    assert drafts['items'][0]['source_sha256']==recipe.source_sha256
    assert client.get('/v1/coach/recipe-drafts',headers=env['other']).json()['items']==[]
    assert client.get('/v1/coach/recipe-drafts').status_code==401
    restored=client.get('/v1/coach/current',headers=env['headers']).json()['journey']
    assert restored['recipe_snapshot']['id']==recipe.id


def test_recipe_id_cannot_overwrite_active_cooking_record(env):
    client=env['client']
    state=client.post('/v1/coach/events',headers=env['headers'],json={'action':'start_custom','dish_title':'מנה חדשה'}).json()
    recipe=import_recipe(RecipeImport(title='קרפצ׳יו סלק',text=TEXT)).model_dump()
    recipe['id']=state['id']
    response=client.post('/v1/coach/events',headers=env['headers'],json={
        'action':'attach_recipe','journey_id':state['id'],'expected_revision':state['revision'],'recipe_snapshot':recipe})
    assert response.status_code==200,response.text
    assert client.get('/v1/coach/current',headers=env['headers']).json()['journey']['id']==state['id']
    assert len(client.get('/v1/coach/recipe-drafts',headers=env['headers']).json()['items'])==1
