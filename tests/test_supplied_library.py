import hashlib
import json
import shutil

import pytest
import yaml
from app.ontology_bridge import DEFAULT_VAULT_ROOT
from app.practical_knowledge import _signature

ROOT = DEFAULT_VAULT_ROOT / 'Culinary-Knowledge'
FULL = ROOT / '09_Sources/Full-Books'


def test_three_epubs_and_invalid_pdf_are_captured_without_activation():
    catalog = json.loads((FULL / 'supplied-library-2026-11-08.json').read_text(encoding='utf-8'))
    assert catalog['owner_id'] == 'owner'
    assert [b['captured_sections'] for b in catalog['books']] == [100, 88, 18, 4]
    assert catalog['books'][-1]['file_classification'] == 'PROMOTIONAL_DOCUMENT_NOT_BOOK'
    for book in catalog['books']:
        report = json.loads((FULL / f'{book["slug"]}-coverage.json').read_text(encoding='utf-8'))
        assert report['expected_sections'] == report['captured_sections']
        assert report['runtime_status'] == 'NOT_ACTIVE_PENDING_REVIEW'
        asset = ROOT / report['asset_path']
        if not asset.exists():
            pytest.skip('Private original books are not distributed through Git')
        assert hashlib.sha256(asset.read_bytes()).hexdigest() == report['source_sha256']
        for record in report['records']:
            path = ROOT / record['path']
            assert hashlib.sha256(path.read_bytes()).hexdigest() == record['sha256']
    pending = json.loads((FULL / 'supplied-20261108-pending-manifest.json').read_text(encoding='utf-8'))
    active = {record[0] for record in _signature(ROOT)}
    assert len(pending['records']) == 10
    for record in pending['records']:
        assert pending['status'] == 'APPROVED'
        assert record['id'] in active
        assert hashlib.sha256((ROOT / record['path']).read_bytes()).hexdigest() == record['sha256']


def test_library_metadata_and_text_are_private_to_owner(env):
    target_root = env['root'] / 'Culinary-Knowledge'
    target = target_root / '09_Sources/Full-Books'
    target.mkdir(parents=True)
    catalog = json.loads((FULL / 'supplied-library-2026-11-08.json').read_text(encoding='utf-8'))
    shutil.copyfile(FULL / 'supplied-library-2026-11-08.json', target / 'supplied-library-2026-11-08.json')
    for book in catalog['books']:
        filename = f'{book["slug"]}-coverage.json'
        shutil.copyfile(FULL / filename, target / filename)
    private = target / 'private-source.md'
    private.write_text('---\n' + yaml.safe_dump({
        'id': 'private-source', 'name': 'Private book', 'type': 'SOURCE_PAGE',
        'private_owner_id': 'owner'}) + '---\n\nPrivate full text.', encoding='utf-8')
    client = env['client']
    assert client.get('/v1/ontology/library').status_code in (401, 403)
    assert client.get('/v1/ontology/library', headers=env['other']).status_code == 404
    response = client.get('/v1/ontology/library', headers=env['headers'])
    assert response.status_code == 200
    assert len(response.json()['books']) == 4
    assert 'source_filename' not in response.text and 'source_sha256' not in response.text
    assert client.get('/v1/ontology/nodes/private-source').status_code == 404
    assert client.get('/v1/ontology/nodes?q=private').json()['items'] == []
    assert client.get('/v1/ontology/summary').json()['total_nodes'] == 0
    assert client.post('/v1/ontology/diagnose', json={'node_id': 'private-source'}).status_code == 404
    path = '/v1/ontology/private/nodes/private-source'
    assert client.get(path, headers=env['other']).status_code == 404
    assert 'Private full text.' in client.get(path, headers=env['headers']).json()['body']
