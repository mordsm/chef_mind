import hashlib
import json

import pytest
from app.coach import CoachCommand, JourneyState, apply_command
from app.ontology_bridge import DEFAULT_VAULT_ROOT, diagnose_prerequisites, load_ontology
from app.practical_knowledge import cooking_defaults, practical_tips

ROOT = DEFAULT_VAULT_ROOT / 'Culinary-Knowledge'
FULL = ROOT / '09_Sources/Full-Books'


def test_complete_spine_capture_includes_div_prose_and_keeps_source_anchors():
    coverage = json.loads((FULL / 'mcgee-keys-coverage.json').read_text(encoding='utf-8'))
    assert coverage['spine_sections'] == coverage['captured_sections'] == 44
    if not (FULL / 'Keys-2010').exists():
        pytest.skip('Private full book is not distributed through Git')
    assert sum(r['characters'] for r in coverage['sections']) > 800_000
    for row in coverage['sections']:
        assert hashlib.sha256((ROOT / row['path']).read_bytes()).hexdigest() == row['sha256']
    data = load_ontology()
    tips = [n for n in data['nodes'] if n['id'].startswith('EVD-MCGEE-KEYS-')]
    assert len(tips) == 16
    for node in tips:
        ref = node['metadata']['sources'][0]
        section = next(r for r in coverage['sections'] if r['epub_member'] == ref['epub_member'])
        source_text = (ROOT / section['path']).read_text(encoding='utf-8').split('---', 2)[2]
        assert ' '.join(ref['evidence_anchor'].split()) in ' '.join(source_text.split())
        assert node['metadata']['runtime_use'] == 'EXPLANATION_ONLY'
        assert ref['source_sha256'] == coverage['source_sha256']


def test_owner_approved_book_tips_are_traceable_and_active():
    tips = practical_tips('פטריות')
    selected = [t for t in tips if 'SRC-MCGEE-KEYS-2010' in t['source_ids']]
    assert selected
    approval = json.loads((FULL / 'mcgee-keys-approval.json').read_text(encoding='utf-8'))
    assert approval['status'] == 'APPROVED'
    assert approval['approved_by'] == 'human_owner'
    assert len(approval['records']) == 16
    for record in approval['records']:
        assert hashlib.sha256((ROOT / record['path']).read_bytes()).hexdigest() == record['sha256']
        assert record['reviewed_sha256'] != record['sha256']
    assert cooking_defaults('פטריות', 'pan_sear') == {}


def test_new_journey_displays_owner_approved_book_tip():
    state = apply_command(None, CoachCommand(action='start_custom', dish_title='פטריות'), 1)
    restored = JourneyState.model_validate(state).model_dump()
    tips = [t for t in restored['context']['tips'] if 'SRC-MCGEE-KEYS-2010' in t['source_ids']]
    assert tips and tips[0]['runtime_use'] == 'EXPLANATION_ONLY'
    assert tips[0]['checkpoints']


def test_pending_human_review_cannot_enter_index_even_if_manifest_contains_it(monkeypatch):
    from app import practical_knowledge as knowledge
    node = {'id': 'pending', 'sha256': 'hash', 'metadata': {
        'source_text_checked': True, 'human_review_status': 'PENDING', 'project_scope': 'chef_mind'}}
    monkeypatch.setattr(knowledge, '_parse_markdown_file', lambda *args: node)
    assert knowledge._index.__wrapped__((('pending', 'hash', 'unused.md', 1, 1),)) == ()


@pytest.mark.parametrize('query,expected', [
    ('גזר מאודה', False), ('תפוחי אדמה', False),
    ('גזר ברוטב עגבניות', True), ('בצל עם לימון', True),
    ('ירקות בחומץ', True), ('ירקות בנוזל חומצי', True),
])
def test_vegetable_acid_tip_requires_acid_context(query, expected):
    tips = practical_tips(query)
    assert any('EVD-MCGEE-KEYS-002' in tip['source_ids'] for tip in tips) is expected


def test_full_source_requires_authentication_and_is_not_an_executable_rule(env):
    if not (FULL / 'Keys-2010').exists():
        pytest.skip('Private full book is local only')
    client = env['client']
    node_id = 'BOOK-MCGEE-KEYS-SEC-018'
    public = client.get(f'/v1/ontology/nodes/{node_id}')
    assert public.status_code == 200
    assert public.json()['body'] == ''
    assert client.get(f'/v1/ontology/private/nodes/{node_id}').status_code in (401, 403)
    private = client.get(f'/v1/ontology/private/nodes/{node_id}', headers=env['headers'])
    assert private.status_code == 200
    assert 'Wash dirty mushrooms' in private.json()['body']
    assert diagnose_prerequisites(None, node_id)['status'] == 'reference_only'
