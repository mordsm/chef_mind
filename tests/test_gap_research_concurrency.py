from concurrent.futures import ThreadPoolExecutor
from threading import Barrier, Event

from app.config import Settings
from app.db import Base, CookingRecord, make_engine
from app.main import create_app
from app.recipe_import import snapshot
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session


def test_concurrent_personal_recipe_edits_do_not_overwrite(tmp_path):
    token = 'recipe-concurrency-token-at-least-24-characters'
    database = (tmp_path / 'recipe-concurrency.sqlite').as_posix()
    settings = Settings(_env_file=None, database_url='sqlite+pysqlite:///' + database,
                        sync_enabled=False, api_keys={token: {'user_id': 'owner', 'role': 'reviewer'}})
    engine = make_engine(settings.database_url)
    Base.metadata.create_all(engine)
    headers = {'Authorization': 'Bearer ' + token}
    recipe = snapshot('Dish', '', ['water'], ['Stir.'], 'pasted').model_dump()
    with TestClient(create_app(settings, engine)) as client:
        saved = client.post('/v1/recipes/library', headers=headers, json={'action': 'save', 'recipe': recipe}).json()
        barrier = Barrier(2)

        def edit(ingredient):
            barrier.wait(timeout=10)
            return client.post('/v1/recipes/library', headers=headers, json={
                'action': 'edit', 'recipe_id': recipe['id'], 'recipe': {**recipe, 'ingredients': [ingredient]},
                'expected_revision': saved['revision'],
            })

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(edit, ('salt', 'pepper')))
        assert sorted(response.status_code for response in results) == [200, 409]
        row = client.get('/v1/recipes/library', headers=headers).json()['items'][0]
        assert row['original'] == recipe
        assert row['edited_recipe']['ingredients'] in (['salt'], ['pepper'])
        assert len(row['edit_history']) == 1
    engine.dispose()


def test_concurrent_research_notes_do_not_overwrite(tmp_path):
    token = 'gap-concurrency-token-at-least-24-characters'
    database = (tmp_path / 'gap-concurrency.sqlite').as_posix()
    settings = Settings(_env_file=None, database_url='sqlite+pysqlite:///' + database,
                        sync_enabled=False, api_keys={token: {'user_id': 'owner', 'role': 'reviewer'}})
    engine = make_engine(settings.database_url)
    Base.metadata.create_all(engine)
    recipe = snapshot('Dish', '', ['water'], ['Stir in bowl.'], 'pasted').model_dump()
    with Session(engine) as session:
        session.add(CookingRecord(owner_id='owner', cooking_id='draft', revision=1,
                    state={'kind': 'recipe_draft', 'recipe': recipe}, decision={}))
        session.commit()
    headers = {'Authorization': 'Bearer ' + token}
    with TestClient(create_app(settings, engine)) as client:
        gaps = client.get('/v1/recipes/knowledge-gaps', headers=headers).json()['items']
        gap, new_gap = gaps[0]['gap_id'], gaps[1]['gap_id']
        path = '/v1/recipes/knowledge-gaps/research'
        creation_barrier = Barrier(2)

        def create(note):
            creation_barrier.wait(timeout=10)
            return client.post(path, headers=headers, json={'gap_id': new_gap, 'note': note,
                                                            'expected_revision': 0})

        with ThreadPoolExecutor(max_workers=2) as pool:
            created = list(pool.map(create, ('First', 'Second')))
        assert sorted(response.status_code for response in created) == [200, 409]
        assert len(client.get(path + '/' + new_gap, headers=headers).json()['item']['notes']) == 1
        assert client.post(path, headers=headers, json={'gap_id': gap, 'note': 'Initial',
                                                        'expected_revision': 0}).status_code == 200
        barrier = Barrier(2)

        def write(note):
            barrier.wait(timeout=10)
            return client.post(path, headers=headers, json={'gap_id': gap, 'note': note, 'expected_revision': 1})

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(write, ('First', 'Second')))
        assert sorted(response.status_code for response in results) == [200, 409]
        record = client.get(path + '/' + gap, headers=headers).json()['item']
        assert record['revision'] == 2
        assert len(record['notes']) == 2
        assert record['notes'][0]['text'] == 'Initial'
        assert record['notes'][1]['text'] in ('First', 'Second')
        mixed_barrier = Barrier(2)

        def mixed(kind):
            mixed_barrier.wait(timeout=10)
            if kind == 'note':
                return client.post(path, headers=headers, json={'gap_id': gap, 'note': 'Third',
                                                                'expected_revision': 2})
            return client.post('/v1/recipes/knowledge-gaps/search', headers=headers,
                               json={'gap_id': gap, 'expected_revision': 2})

        with ThreadPoolExecutor(max_workers=2) as pool:
            mixed_results = list(pool.map(mixed, ('note', 'search')))
        assert sorted(response.status_code for response in mixed_results) == [200, 409]
        final = client.get(path + '/' + gap, headers=headers).json()['item']
        assert final['revision'] == 3
        assert len(final['notes']) + len(final.get('searches', [])) == 3
    engine.dispose()


def test_concurrent_draft_attachments_preserve_previous_snapshots(tmp_path):
    token = 'draft-concurrency-token-at-least-24-characters'
    database = (tmp_path / 'draft-concurrency.sqlite').as_posix()
    settings = Settings(_env_file=None, database_url='sqlite+pysqlite:///' + database,
                        sync_enabled=False, api_keys={token: {'user_id': 'owner', 'role': 'reviewer'}})
    engine = make_engine(settings.database_url)
    Base.metadata.create_all(engine)
    headers = {'Authorization': 'Bearer ' + token}
    recipe = snapshot('Dish', '', ['onion'], ['Stir onion.'], 'pasted').model_dump()
    with TestClient(create_app(settings, engine)) as client:
        journeys = []
        for title in ('Dish one', 'Dish two'):
            start = client.post('/v1/coach/events', headers=headers,
                                json={'action': 'start_custom', 'dish_title': title}).json()
            attached = client.post('/v1/coach/events', headers=headers,
                                   json={'action': 'attach_recipe', 'journey_id': start['id'],
                                         'expected_revision': start['revision'], 'recipe_snapshot': recipe})
            assert attached.status_code == 200
            journeys.append(attached.json())
        barrier = Barrier(2)

        def attach(index):
            updated = {**recipe, 'steps': [dict(recipe['steps'][0], why=f'Explanation {index}')]}
            barrier.wait(timeout=10)
            return client.post('/v1/coach/events', headers=headers,
                               json={'action': 'attach_recipe', 'journey_id': journeys[index]['id'],
                                     'expected_revision': journeys[index]['revision'], 'recipe_snapshot': updated})

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(attach, (0, 1)))
        assert sorted(response.status_code for response in results) == [200, 409]
        assert next(response for response in results if response.status_code == 409).json()['code'] == 'STATE_CONFLICT'
        history = client.get('/v1/coach/recipe-drafts/' + recipe['id'] + '/history', headers=headers).json()['items']
        current = client.get('/v1/coach/recipe-drafts', headers=headers).json()['items'][0]
        explanations = [item['recipe']['steps'][0]['why'] for item in history] + [current['steps'][0]['why']]
        assert explanations.count('') == 1
        assert len(explanations) == 2 and explanations[1] in ('Explanation 0', 'Explanation 1')
    engine.dispose()


def test_concurrent_updates_to_active_draft_do_not_erase_history(tmp_path):
    token = 'active-draft-token-at-least-24-characters'
    database = (tmp_path / 'active-draft.sqlite').as_posix()
    settings = Settings(_env_file=None, database_url='sqlite+pysqlite:///' + database,
                        sync_enabled=False, api_keys={token: {'user_id': 'owner', 'role': 'reviewer'}})
    engine = make_engine(settings.database_url)
    Base.metadata.create_all(engine)
    headers = {'Authorization': 'Bearer ' + token}
    recipe = snapshot('Dish', '', ['onion'], ['Stir onion.'], 'pasted').model_dump()
    with TestClient(create_app(settings, engine)) as client:
        start = client.post('/v1/coach/events', headers=headers,
                            json={'action': 'start_custom', 'dish_title': 'Dish'}).json()
        current = client.post('/v1/coach/events', headers=headers,
                              json={'action': 'attach_recipe', 'journey_id': start['id'],
                                    'expected_revision': start['revision'], 'recipe_snapshot': recipe}).json()
        barrier = Barrier(2)

        def attach(index):
            updated = {**recipe, 'steps': [dict(recipe['steps'][0], why=f'Explanation {index}')]}
            barrier.wait(timeout=10)
            return client.post('/v1/coach/events', headers=headers,
                               json={'action': 'attach_recipe', 'journey_id': current['id'],
                                     'expected_revision': current['revision'], 'recipe_snapshot': updated})

        with ThreadPoolExecutor(max_workers=2) as pool:
            responses = list(pool.map(attach, (0, 1)))
        assert sorted(response.status_code for response in responses) == [200, 409]
        history = client.get('/v1/coach/recipe-drafts/' + recipe['id'] + '/history', headers=headers).json()['items']
        assert len(history) == 1 and history[0]['recipe'] == recipe
    engine.dispose()


def test_new_active_journey_blocks_inflight_old_update(tmp_path, monkeypatch):
    from app.coach import apply_command

    token = 'new-journey-race-token-at-least-24-characters'
    database = (tmp_path / 'new-journey-race.sqlite').as_posix()
    settings = Settings(_env_file=None, database_url='sqlite+pysqlite:///' + database,
                        sync_enabled=False, api_keys={token: {'user_id': 'owner', 'role': 'reviewer'}})
    engine = make_engine(settings.database_url)
    Base.metadata.create_all(engine)
    headers = {'Authorization': 'Bearer ' + token}
    recipe = snapshot('Dish', '', ['onion'], ['Stir onion.'], 'pasted').model_dump()
    entered, release = Event(), Event()

    def delayed(previous, command, *args, **kwargs):
        if command.action == 'attach_recipe':
            entered.set()
            assert release.wait(timeout=20)
        return apply_command(previous, command, *args, **kwargs)

    with TestClient(create_app(settings, engine)) as client:
        old = client.post('/v1/coach/events', headers=headers,
                          json={'action': 'start_custom', 'dish_title': 'Old'}).json()
        monkeypatch.setattr('app.coach.apply_command', delayed)
        with ThreadPoolExecutor(max_workers=1) as pool:
            pending = pool.submit(client.post, '/v1/coach/events', headers=headers,
                                  json={'action': 'attach_recipe', 'journey_id': old['id'],
                                        'expected_revision': old['revision'], 'recipe_snapshot': recipe})
            assert entered.wait(timeout=20)
            new = client.post('/v1/coach/events', headers=headers,
                              json={'action': 'start_custom', 'dish_title': 'New'})
            assert new.status_code == 200
            release.set()
            stale = pending.result(timeout=20)
        assert stale.status_code == 409
        assert client.get('/v1/coach/current', headers=headers).json()['journey']['id'] == new.json()['id']
    engine.dispose()
