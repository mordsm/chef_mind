import json
import shutil

import pytest
from app.library_workbench import load_workbench, recipe_choice
from app.ontology_bridge import DEFAULT_VAULT_ROOT
from app.recipe_import import RecipeSnapshot

ROOT = DEFAULT_VAULT_ROOT / 'Culinary-Knowledge'
FULL = ROOT / '09_Sources/Full-Books'
pytestmark = pytest.mark.skipif(not (FULL / 'library-workbench.json').exists(), reason='Private local book index not present')


def test_workbench_includes_old_and_new_books_and_source_bound_recipes():
    _, data = load_workbench(DEFAULT_VAULT_ROOT, 'owner')
    assert len(data['recipes']) == 165
    assert len({r['snapshot']['id'] for r in data['recipes']}) == 165
    assert {'SRC-NOSRAT-2017', 'SRC-AVIR-2019', 'SRC-MCGEE-2004', 'SRC-FOODLAB-2015',
            'SRC-MCGEE-KEYS-2010', 'SRC-SUE-QUINN-SUGAR-FREE'} <= {b['source_id'] for b in data['books']}
    for row in data['recipes']:
        recipe = recipe_choice(DEFAULT_VAULT_ROOT, 'owner', row['snapshot']['id'])
        RecipeSnapshot.model_validate(recipe)
        assert recipe.acquisition == 'local_book'
        assert recipe.ingredients and all(s.text for s in recipe.steps)
    assert any(t['review_status'] == 'HUMAN_APPROVED' for t in data['tips'])
    supplied = [t for t in data['tips'] if t['node_id'].startswith('EVD-SUPPLIED-20261108-')]
    assert len(supplied) == 10
    assert all(t['review_status'] == 'HUMAN_APPROVED' and t['active'] for t in supplied)
    assert len(data['affinities']) > 100
    assert any('פטריות קרמיני' in a['text'] for a in data['affinities'])


def test_owner_access_and_changed_source_block_recipe_adoption(env):
    target_root = env['root'] / 'Culinary-Knowledge'
    target = target_root / '09_Sources/Full-Books'
    target.mkdir(parents=True)
    data = json.loads((FULL / 'library-workbench.json').read_text(encoding='utf-8'))
    data['recipes'] = data['recipes'][:1]
    (target / 'library-workbench.json').write_text(json.dumps(data), encoding='utf-8')
    row = data['recipes'][0]
    source = target_root / row['source_path']
    source.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ROOT / row['source_path'], source)
    client = env['client']
    path = '/v1/ontology/library/recipes/' + row['snapshot']['id']
    assert client.get('/v1/ontology/library/workbench').status_code in (401, 403)
    assert client.get('/v1/ontology/library/workbench', headers=env['other']).status_code == 404
    assert client.get(path, headers=env['headers']).status_code == 200
    source.write_text(source.read_text(encoding='utf-8') + '\nChanged source.', encoding='utf-8')
    assert client.get(path, headers=env['headers']).status_code == 409


def test_complete_native_recipe_inventory_preserves_groups_and_preference_flags():
    native = json.loads((FULL / 'supplied-native-recipes.json').read_text(encoding='utf-8'))
    assert [c['recipes'] for c in native['coverage']] == [64, 99]
    brittle = next(r for r in native['recipes'] if r['snapshot']['title'].startswith('Almond Brittle'))
    assert 'For Caramelized Pear Ice Cream' in brittle['snapshot']['ingredients']
    assert 'For Almond Brittle' in brittle['snapshot']['ingredients']
    assert '¾ cup light agave nectar' in brittle['snapshot']['ingredients']
    assert 'agave' in brittle['sweetener_mentions']
    assert 'sugar' in brittle['sweetener_mentions']
    apples = next(r for r in native['recipes'] if r['snapshot']['book_source']['node_id'].endswith('SEC-014')
                  and r['snapshot']['book_source']['source_id'] == 'SRC-SUE-QUINN-SUGAR-FREE')
    assert not apples['sweetener_mentions']
    assert any('1kg' in x for x in apples['snapshot']['ingredients'])
    assert not any(r['snapshot']['title'] == 'Stir-Fried Red Quinoa' for r in native['recipes'])
