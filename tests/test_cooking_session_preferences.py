from pathlib import Path

from app.chef_assistant import answer_question
from app.coach import CoachCommand, JourneyState, apply_command
from app.config import Settings
from app.provider import ProviderMonitor
from app.recipe_import import snapshot


def test_stuffed_recipe_has_no_cut_or_thickness_question():
    state = apply_command(None, CoachCommand(action='start_custom', dish_title='ממולאים בירקות ואורז קלים להכנה'))
    recipe = snapshot(state['dish_title'], '', ['אורז', 'פלפלים', 'בצל'], ['ערבב את המילוי.', 'מלא את הפלפלים.'], 'pasted')
    state = apply_command(state, CoachCommand(action='attach_recipe', recipe_snapshot=recipe, expected_revision=state['revision']))
    assert not state['station_protocol']['next_question']
    assert not any(x['key'] == 'cut' for x in state['intake_guidance']['missing'])


def test_automatic_advice_does_not_replace_answer_or_pollute_chat(monkeypatch):
    settings = Settings(_env_file=None)
    monitor = ProviderMonitor(settings)
    monkeypatch.setattr('app.chef_assistant.local_answer', lambda *args: 'הכן את הקערה לפני הערבוב.')
    state = apply_command(None, CoachCommand(action='start_custom', dish_title='סלט ירקות'))
    state['assistant_reply'] = {'text': 'תשובה לשאלה הקודמת', 'status': 'answered'}
    command = CoachCommand(action='select_step', assistant_provider='local')
    answer_question(state, command, settings, monitor, 'owner')
    assert state['assistant_reply']['text'] == 'תשובה לשאלה הקודמת'
    assert state['assistant_tips']['text'] == 'הכן את הקערה לפני הערבוב.'
    assert not state['assistant_history']
    JourneyState.model_validate(state)
    command = CoachCommand(action='ask', message='איזו קערה?', assistant_provider='local')
    answer_question(state, command, settings, monitor, 'owner')
    assert state['assistant_reply']['question'] == 'איזו קערה?'
    assert len(state['assistant_history']) == 2


def test_saved_recipe_is_reused_for_same_dish_and_exported_privately(env):
    client, headers = env['client'], env['headers']

    def event(**command):
        response = client.post('/v1/coach/events', headers=headers, json=command)
        assert response.status_code == 200, response.text
        return response.json()

    original = event(action='start_custom', dish_title='הממולאים שלי')
    recipe = snapshot('ממולאים בירקות ואורז', 'https://example.com/recipe', ['אורז', 'פלפלים'], ['ערבב את המילוי.', 'מלא את הפלפלים.'], 'pasted')
    state = event(action='attach_recipe', journey_id=original['id'], expected_revision=original['revision'], recipe_snapshot=recipe.model_dump())
    reused = event(action='start_custom', dish_title='הממולאים שלי')
    assert reused['id'] != original['id']
    assert reused['recipe_snapshot']['id'] == recipe.id
    assert [step['instruction'] for step in reused['custom_steps']] == [step.text for step in recipe.steps]
    other = event(action='start_custom', dish_title='מנה אחרת לחלוטין')
    assert other.get('recipe_snapshot') is None
    body = {'action': 'ask', 'journey_id': state['id']}
    assert client.post('/v1/coach/obsidian-export', json=body).status_code in (401, 403)
    assert client.post('/v1/coach/obsidian-export', headers=env['other'], json=body).status_code == 404
    exported = client.post('/v1/coach/obsidian-export', headers=headers, json=body)
    assert exported.status_code == 200, exported.text
    path = Path(env['root']) / exported.json()['relative_path']
    text = path.read_text(encoding='utf-8')
    assert recipe.title in text and 'מלא את הפלפלים.' in text and recipe.url in text
    assert 'private_owner_id: owner' in text


def test_external_model_is_default():
    assert Settings(_env_file=None).assistant_default_provider == 'openai'


def test_cooking_change_persists_only_for_owner_and_stale_write_fails(env):
    client, headers = env['client'], env['headers']
    started = client.post('/v1/coach/events', headers=headers, json={'action': 'start_custom', 'dish_title': 'סלט'}).json()
    recipe = snapshot('סלט', '', ['2 עגבניות'], ['חתוך עגבניות.'], 'pasted').model_dump()
    attached = client.post('/v1/coach/events', headers=headers, json={'action': 'attach_recipe', 'journey_id': started['id'],
                           'expected_revision': started['revision'], 'recipe_snapshot': recipe}).json()
    assert attached['recipe_coverage']['wiki_checked'] is False
    assert attached['recipe_coverage']['gaps'][0]['step_id'] == recipe['steps'][0]['id']
    from app.db import CookingRecord
    from sqlalchemy import select
    from sqlalchemy.orm import Session
    with Session(env['engine']) as session:
        draft = session.scalar(select(CookingRecord).where(CookingRecord.owner_id == 'owner',
                               CookingRecord.state['kind'].as_string() == 'recipe_draft'))
        draft.state = {key: value for key, value in draft.state.items() if key != 'recipe_coverage'}
        session.commit()
    gaps = client.get('/v1/recipes/knowledge-gaps', headers=headers).json()['items']
    assert any(gap['field'] == 'why' and gap['recipes'][0]['recipe_id'] == recipe['id'] for gap in gaps)
    assert all(not gap['wiki_checked'] and not gap['sources_checked'] for gap in gaps)
    assert client.get('/v1/recipes/knowledge-gaps', headers=env['other']).json()['items'] == []
    body = {'action': 'record_change', 'journey_id': attached['id'], 'expected_revision': attached['revision'],
            'change_kind': 'quantity', 'change_before': '2 עגבניות', 'change_after': '3 עגבניות'}
    result = client.post('/v1/coach/events', headers=headers, json=body)
    assert result.status_code == 200, result.text
    assert result.json()['cooking_changes'][0]['after'] == '3 עגבניות'
    assert client.post('/v1/coach/events', headers=headers, json=body).status_code == 409
    restored = client.get('/v1/coach/current', headers=headers).json()['journey']
    assert len(restored['cooking_changes']) == 1
    assert restored['recipe_coverage'] == attached['recipe_coverage']
    assert restored['recipe_snapshot'] == attached['recipe_snapshot']
    other = client.get('/v1/coach/current', headers=env['other']).json()
    assert other['journey'] is None
    finished = client.post('/v1/coach/events', headers=headers, json={'action': 'finish', 'journey_id': restored['id'],
                           'expected_revision': restored['revision']}).json()
    pending = client.get('/v1/recipes/pending-decisions', headers=headers).json()['items']
    assert len(pending) == 1 and pending[0]['recipe_id'] == recipe['id']
    assert client.get('/v1/recipes/pending-decisions', headers=env['other']).json()['items'] == []
    resolve = {'journey_id': finished['id'], 'expected_revision': pending[0]['revision']}
    assert client.post('/v1/recipes/pending-decisions/resolve', headers=env['other'], json=resolve).status_code == 404
    assert client.post('/v1/recipes/pending-decisions/resolve', headers=headers, json=resolve).status_code == 200
    assert client.post('/v1/recipes/pending-decisions/resolve', headers=headers, json=resolve).status_code == 409
    assert client.get('/v1/recipes/pending-decisions', headers=headers).json()['items'] == []
    reviewed = client.post('/v1/coach/events', headers=headers, json={'action': 'review_changes', 'journey_id': finished['id'],
                           'expected_revision': finished['revision'],
                           'change_decisions': [{'index': 0, 'disposition': 'shared_proposal'}]})
    assert reviewed.status_code == 200, reviewed.text
    reviews = client.get('/v1/recipes/change-reviews', headers=headers).json()['items']
    assert len(reviews) == 1 and reviews[0]['changes'][0]['disposition'] == 'shared_proposal'
    with Session(env['engine']) as session:
        records = session.scalars(select(CookingRecord).where(CookingRecord.owner_id == 'owner')).all()
        assert all(len(record.cooking_id) <= 80 for record in records)
    assert client.get('/v1/recipes/change-reviews', headers=env['other']).json()['items'] == []
    client.post('/v1/coach/events', headers=headers, json={'action': 'start_custom', 'dish_title': 'מנה אחרת'})
    assert len(client.get('/v1/recipes/change-reviews', headers=headers).json()['items']) == 1


def test_gap_list_groups_exact_steps_and_reports_unassessed_drafts(env):
    from app.db import CookingRecord
    from sqlalchemy.orm import Session

    first = snapshot('מנה א', '', ['מים'], ['מערבבים בקערה.'], 'pasted').model_dump()
    second = snapshot('מנה ב', '', ['מים'], ['מערבבים בקערה.'], 'pasted').model_dump()
    with Session(env['engine']) as session:
        for number, recipe in enumerate((first, second, {'title': 'invalid'})):
            session.add(CookingRecord(owner_id='owner', cooking_id='gap_test_' + str(number), revision=1,
                                      state={'kind': 'recipe_draft', 'recipe': recipe}, decision={}))
        session.commit()
    result = env['client'].get('/v1/recipes/knowledge-gaps', headers=env['headers']).json()
    assert result['unassessed_drafts'] == 1 and result['truncated'] is False
    why = next(gap for gap in result['items'] if gap['field'] == 'why')
    assert {item['recipe_id'] for item in why['recipes']} == {first['id'], second['id']}
    assert why['sources_checked'] == [] and why['wiki_checked'] is False


def test_gap_list_recomputes_stale_coverage_and_handles_invalid_snapshots(env):
    from app.db import CookingRecord
    from sqlalchemy.orm import Session

    recipe = snapshot('???', '', ['???'], ['??????? ?????.'], 'pasted').model_dump()
    with Session(env['engine']) as session:
        for number, item in enumerate((recipe, {'title': 'invalid'})):
            session.add(CookingRecord(owner_id='owner', cooking_id=f'stale_gap_{number}', revision=1,
                state={'kind': 'recipe_draft', 'recipe': item,
                       'recipe_coverage': {'gaps': [{'step_id': 'stale', 'missing': ['why']}]}}, decision={}))
        session.commit()
    response = env['client'].get('/v1/recipes/knowledge-gaps', headers=env['headers'])
    assert response.status_code == 200
    result = response.json()
    assert result['unassessed_drafts'] == 1
    assert any(item['field'] == 'why' and item['recipes'][0]['recipe_id'] == recipe['id']
               for item in result['items'])
    assert env['client'].get('/v1/recipes/knowledge-gaps', headers=env['other']).json()['items'] == []


def test_gap_research_is_private_revisioned_and_unverified(env):
    client, headers = env['client'], env['headers']
    from app.db import CookingRecord
    from sqlalchemy.orm import Session

    recipe = snapshot('Dish', '', ['water'], ['Stir in a bowl.'], 'pasted').model_dump()
    with Session(env['engine']) as session:
        session.add(CookingRecord(owner_id='owner', cooking_id='note_draft', revision=1,
                    state={'kind': 'recipe_draft', 'recipe': recipe}, decision={}))
        session.commit()
    gap_id = client.get('/v1/recipes/knowledge-gaps', headers=headers).json()['items'][0]['gap_id']
    body = {'gap_id': gap_id, 'note': 'Check the source later', 'expected_revision': 0}
    created = client.post('/v1/recipes/knowledge-gaps/research', headers=headers, json=body)
    assert created.status_code == 200, created.text
    assert created.json()['revision'] == 1
    assert created.json()['recipes_at_creation'][0]['recipe_id'] == recipe['id']
    assert created.json()['notes'][0]['verification'] == 'USER_ENTERED_UNVERIFIED'
    assert client.post('/v1/recipes/knowledge-gaps/research', headers=headers, json=body).status_code == 409
    assert client.get('/v1/recipes/knowledge-gaps/research', headers=env['other']).json()['items'] == []
    detail = '/v1/recipes/knowledge-gaps/research/' + gap_id
    assert client.get(detail, headers=headers).json()['item']['revision'] == 1
    assert client.get(detail, headers=env['other']).json()['item'] is None
    assert client.get('/v1/recipes/knowledge-gaps/research/invalid', headers=headers).status_code == 422
    assert client.post('/v1/recipes/knowledge-gaps/research', headers=env['other'], json=body).status_code == 404
    updated = client.post('/v1/recipes/knowledge-gaps/research', headers=headers,
                          json={**body, 'note': 'Another observation', 'kind': 'source_proposed', 'expected_revision': 1})
    assert updated.status_code == 200 and updated.json()['revision'] == 2
    assert updated.json()['notes'][-1]['kind'] == 'source_proposed'
    assert len(client.get('/v1/recipes/knowledge-gaps/research', headers=headers).json()['items'][0]['notes']) == 2
    assert client.post('/v1/recipes/knowledge-gaps/research', headers=headers,
                       json={**body, 'gap_id': 'bad'}).status_code == 422


def test_duplicate_step_ids_are_reported_as_unassessed(env):
    from app.db import CookingRecord
    from sqlalchemy.orm import Session

    recipe = snapshot('Dish', '', ['water'], ['Stir.', 'Cook.'], 'pasted').model_dump()
    recipe['steps'][1]['id'] = recipe['steps'][0]['id']
    with Session(env['engine']) as session:
        session.add(CookingRecord(owner_id='owner', cooking_id='duplicate_steps', revision=1,
                    state={'kind': 'recipe_draft', 'recipe': recipe}, decision={}))
        session.commit()
    result = env['client'].get('/v1/recipes/knowledge-gaps', headers=env['headers']).json()
    assert result['unassessed_drafts'] == 1
    assert result['items'] == []


def test_gap_candidates_require_owner_and_active_revision(env, document):
    from app.db import CookingRecord
    from conftest import approve, import_doc
    from sqlalchemy.orm import Session

    recipe = snapshot('Dish', '', ['onion'], ['Stir onion.'], 'pasted').model_dump()
    with Session(env['engine']) as session:
        for owner in ('owner', 'other'):
            session.add(CookingRecord(owner_id=owner, cooking_id='candidate_draft', revision=1,
                        state={'kind': 'recipe_draft', 'recipe': recipe}, decision={}))
        session.commit()
    client, headers = env['client'], env['headers']
    gaps = client.get('/v1/recipes/knowledge-gaps', headers=headers).json()['items']
    gap_id = next(gap['gap_id'] for gap in gaps if gap['field'] == 'why')
    document['units'][0]['exceptions'] = ['Do not apply in this condition']
    document['units'][0]['safety_notes'] = ['Safety test note']
    document['units'][0]['required_ingredients'] = ['onion']
    draft = import_doc(env, document)
    search_body = {'gap_id': gap_id, 'expected_revision': 0}
    initial = client.post('/v1/recipes/knowledge-gaps/search', headers=headers, json=search_body)
    assert initial.status_code == 200 and initial.json()['items'] == []
    related = snapshot('Another dish', '', ['onion'], ['Stir onion.'], 'pasted').model_dump()
    with Session(env['engine']) as session:
        session.add(CookingRecord(owner_id='owner', cooking_id='related_draft', revision=1,
                    state={'kind': 'recipe_draft', 'recipe': related}, decision={}))
        session.commit()
    assert approve(env, draft).status_code == 200
    search_body['expected_revision'] = 1
    result = client.post('/v1/recipes/knowledge-gaps/search', headers=headers, json=search_body).json()
    assert result['scope'] == 'owner_active_knowledge_only' and result['wiki_checked'] is False
    assert result['items'][0]['revision_id'] == draft['id']
    assert result['items'][0]['source_id'] == document['source_id']
    assert result['items'][0]['exceptions'] == ['Do not apply in this condition']
    assert result['items'][0]['safety_notes'] == ['Safety test note']
    assert result['items'][0]['required_ingredients'] == ['onion']
    assert result['research_revision'] == 2
    history = client.get('/v1/recipes/knowledge-gaps/research/' + gap_id, headers=headers).json()['item']
    assert history['searches'][1]['candidates'][0]['revision_id'] == draft['id']
    assert {item['recipe_id'] for item in history['recipes_seen']} == {recipe['id'], related['id']}
    assert history['searches'][0]['wiki_checked'] is False
    candidate = result['items'][0]
    proposal = {key: candidate[key] for key in ('source_id', 'revision_id', 'knowledge_id', 'content_hash')}
    proposal.update(gap_id=gap_id, text='Check whether this applies to the step', expected_revision=2)
    path = '/v1/recipes/knowledge-gaps/proposals'
    assert client.post(path, headers=env['other'], json=proposal).status_code == 404
    wrong = {**proposal, 'content_hash': '0' * 64}
    assert client.post(path, headers=headers, json=wrong).status_code == 422
    saved = client.post(path, headers=headers, json=proposal)
    assert saved.status_code == 200, saved.text
    assert saved.json()['proposal']['status'] == 'UNVERIFIED_PROPOSAL'
    assert saved.json()['proposal']['revision_id'] == draft['id']
    assert saved.json()['proposal']['step_text'] == 'Stir onion.'
    assert client.post(path, headers=headers, json=proposal).status_code == 409
    history = client.get('/v1/recipes/knowledge-gaps/research/' + gap_id, headers=headers).json()['item']
    assert history['proposals'][0]['content_hash'] == candidate['content_hash']
    saved_recipe = client.post('/v1/recipes/library', headers=headers, json={'action': 'save', 'recipe': recipe}).json()
    apply = {'gap_id': gap_id, 'proposal_index': 0, 'recipe_id': recipe['id'],
             'expected_research_revision': saved.json()['revision'], 'expected_recipe_revision': saved_recipe['revision']}
    assert client.post('/v1/recipes/knowledge-gaps/apply-proposal', headers=env['other'], json=apply).status_code == 404
    applied = client.post('/v1/recipes/knowledge-gaps/apply-proposal', headers=headers, json=apply)
    assert applied.status_code == 200, applied.text
    enriched = applied.json()['recipe']
    assert enriched['steps'][0]['why'] == proposal['text']
    assert enriched['steps'][0]['why_provenance']['content_hash'] == candidate['content_hash']
    assert enriched['steps'][0]['why_provenance']['status'] == 'UNVERIFIED_PROPOSAL'
    assert client.post('/v1/recipes/knowledge-gaps/apply-proposal', headers=headers, json=apply).status_code == 409
    assert client.get('/v1/recipes/library', headers=headers).json()['items'][0]['original'] == recipe
    assert client.post('/v1/recipes/knowledge-gaps/search', headers=headers, json=search_body).status_code == 409
    other_result = client.post('/v1/recipes/knowledge-gaps/search', headers=env['other'],
                               json={'gap_id': gap_id, 'expected_revision': 0})
    assert other_result.status_code == 200 and other_result.json()['items'] == []


def test_action_gaps_keep_step_and_action_context(env):
    from app.db import CookingRecord
    from app.recipe_import import RecipeActionExplanation
    from sqlalchemy.orm import Session

    recipe = snapshot('Dish', '', ['onion'], ['Cut and stir onion.'], 'pasted')
    recipe.steps[0].action_explanations = [RecipeActionExplanation(action='Cut', why='Smaller pieces'),
                                            RecipeActionExplanation(action='Stir', how='Stir gently')]
    with Session(env['engine']) as session:
        session.add(CookingRecord(owner_id='owner', cooking_id='action_gaps', revision=1,
                    state={'kind': 'recipe_draft', 'recipe': recipe.model_dump()}, decision={}))
        session.commit()
    result = env['client'].get('/v1/recipes/knowledge-gaps', headers=env['headers']).json()
    actions = [item for item in result['items'] if item.get('action_text')]
    assert {(item['action_text'], item['field']) for item in actions} == {('Cut', 'how'), ('Stir', 'why')}
    assert len({item['gap_id'] for item in actions}) == 2
    assert all(item['step_text'] == 'Cut and stir onion.' for item in actions)


def test_duplicate_action_names_remain_distinct_gaps(env):
    from app.db import CookingRecord
    from app.recipe_import import RecipeActionExplanation
    from sqlalchemy.orm import Session

    recipe = snapshot('Dish', '', ['onion'], ['Stir, then stir again.'], 'pasted')
    recipe.steps[0].action_explanations = [RecipeActionExplanation(action='Stir'),
                                            RecipeActionExplanation(action='Stir')]
    with Session(env['engine']) as session:
        session.add(CookingRecord(owner_id='owner', cooking_id='duplicate_actions', revision=1,
                    state={'kind': 'recipe_draft', 'recipe': recipe.model_dump()}, decision={}))
        session.commit()
    result = env['client'].get('/v1/recipes/knowledge-gaps', headers=env['headers']).json()
    gaps = [item for item in result['items'] if item.get('action_text') and item['field'] == 'why']
    assert {item['action_index'] for item in gaps} == {1, 2}
    assert len({item['gap_id'] for item in gaps}) == 2


def test_reattaching_recipe_preserves_private_draft_history(env):
    client, headers = env['client'], env['headers']
    started = client.post('/v1/coach/events', headers=headers,
                          json={'action': 'start_custom', 'dish_title': 'Dish'}).json()
    recipe = snapshot('Dish', '', ['onion'], ['Stir onion.'], 'pasted').model_dump()

    def attach(state, value):
        result = client.post('/v1/coach/events', headers=headers,
                             json={'action': 'attach_recipe', 'journey_id': state['id'],
                                   'expected_revision': state['revision'], 'recipe_snapshot': value})
        assert result.status_code == 200, result.text
        return result.json()

    state = attach(started, recipe)
    state = attach(state, recipe)
    path = '/v1/coach/recipe-drafts/' + recipe['id'] + '/history'
    assert client.get(path, headers=headers).json()['items'] == []
    updated = {**recipe, 'steps': [dict(recipe['steps'][0], action_explanations=[
        {'action': 'Stir', 'why': 'Combine ingredients', 'how': ''}])]}
    attach(state, updated)
    history = client.get(path, headers=headers).json()
    assert len(history['items']) == 1 and history['items'][0]['recipe'] == recipe
    current = client.get('/v1/coach/recipe-drafts', headers=headers).json()['items'][0]
    assert current['steps'][0]['action_explanations'][0]['why'] == 'Combine ingredients'
    assert client.get(path, headers=env['other']).status_code == 404
