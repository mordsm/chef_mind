import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier

import pytest
from alembic import command
from alembic.config import Config
from app.backup import create_backup, restore_backup
from app.config import get_settings
from app.db import CookingRecord, make_engine, session_factory
from sqlalchemy import select
from sqlalchemy.engine import make_url


@pytest.mark.postgres
def test_postgres_isolated_backup_and_restore(tmp_path, monkeypatch):
    source_url = os.environ.get('CHEF_TEST_POSTGRES_URL')
    restore_url = os.environ.get('CHEF_TEST_POSTGRES_RESTORE_URL')
    if not source_url or not restore_url:
        pytest.skip('Dedicated PostgreSQL test and restore databases are not configured')
    if not (make_url(source_url).database or '').endswith('_test') or not (
        make_url(restore_url).database or ''
    ).endswith('_restore') or source_url == restore_url:
        pytest.fail('Refusing nonisolated PostgreSQL recovery targets')
    for url in (source_url, restore_url):
        monkeypatch.setenv('CHEF_DATABASE_URL', url)
        get_settings.cache_clear()

        command.upgrade(Config('alembic.ini'), 'head')
    get_settings.cache_clear()
    source, target = make_engine(source_url), make_engine(restore_url)
    vault = tmp_path / 'vault'
    (vault / 'owner').mkdir(parents=True)
    (vault / 'owner' / 'note.md').write_text('isolated source', encoding='utf-8')
    try:
        with session_factory(source)() as session:
            session.add(CookingRecord(owner_id='recovery-test', cooking_id='recipe', revision=1,
                                      state={'kind': 'recipe_library', 'original': {'title': 'test'}}, decision={}))
            session.commit()
        archive = tmp_path / 'backup.zip'
        create_backup(source, vault, archive, Path('docs/CHEF_CONSTITUTION_0_1.md'))
        result = restore_backup(target, archive, tmp_path / 'vault_restore')
        assert result['status'] == 'restored'
        with session_factory(target)() as session:
            record = session.scalar(select(CookingRecord).where(CookingRecord.owner_id == 'recovery-test'))
            assert record and record.state['original']['title'] == 'test'
        assert (tmp_path / 'vault_restore' / 'owner' / 'note.md').read_text(encoding='utf-8') == 'isolated source'
        with pytest.raises(ValueError, match='nonempty'):
            restore_backup(target, archive, tmp_path / 'second_restore')
    finally:
        source.dispose()
        target.dispose()
        get_settings.cache_clear()


@pytest.mark.postgres
def test_postgres_private_recipe_concurrent_updates(tmp_path):
    from app.config import Settings
    from app.main import create_app
    from app.recipe_import import snapshot
    from fastapi.testclient import TestClient

    url = os.environ.get('CHEF_TEST_POSTGRES_URL')
    if not url:
        pytest.skip('Dedicated PostgreSQL test database is not configured')
    if not (make_url(url).database or '').endswith('_test'):
        pytest.fail('Refusing non-test database')
    tokens = {'a' * 24: {'user_id': 'race-owner', 'role': 'reviewer'},
              'b' * 24: {'user_id': 'race-other', 'role': 'reviewer'}}
    engine = make_engine(url)
    settings = Settings(_env_file=None, database_url=url, vault_root=tmp_path, api_keys=tokens,
                        sync_enabled=False, push_enabled=False, push_worker_enabled=False)
    recipe = snapshot('Recovery race', '', ['water'], ['Stir.'], 'pasted').model_dump()
    headers = {'Authorization': 'Bearer ' + 'a' * 24}
    try:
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
                assert sorted(response.status_code for response in pool.map(edit, ('salt', 'pepper'))) == [200, 409]
            assert client.get('/v1/recipes/library', headers={'Authorization': 'Bearer ' + 'b' * 24}).json()['items'] == []
    finally:
        engine.dispose()
