"""Verify local ingestion without printing API tokens or source text."""
import json
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import ProxyHandler, Request, build_opener

ROOT = Path(__file__).resolve().parents[1]


def main():
    base = 'http://127.0.0.1:8800'
    urlopen = build_opener(ProxyHandler({})).open
    with urlopen(base + '/ready', timeout=10) as response:
        assert response.status == 200
    for path, expected in [('/v1/ontology/library', (401, 403)),
                           ('/v1/ontology/nodes/SRC-SUE-QUINN-SUGAR-FREE', (404,))]:
        try:
            urlopen(base + path, timeout=60)
        except HTTPError as error:
            assert error.code in expected
        else:
            raise AssertionError('Unexpected public access')
    value = next(line.partition('=')[2].strip() for line in (ROOT / '.env').read_text(encoding='utf-8-sig').splitlines()
                 if line.startswith('CHEF_API_KEYS='))
    if value[:1] in ('"', "'") and value[-1:] == value[:1]:
        value = value[1:-1]
    try:
        keys = json.loads(value)
    except ValueError:
        raise RuntimeError('Unable to parse configured local authentication') from None
    key = next(k for k, v in keys.items() if v['user_id'] == 'owner')
    request = Request(base + '/v1/ontology/library', headers={'Authorization': 'Bearer ' + key})
    with urlopen(request, timeout=20) as response:
        books = json.load(response)['books']
    assert [b['captured_sections'] for b in books] == [100, 88, 18, 4]
    request = Request(base + '/v1/ontology/library/workbench', headers={'Authorization': 'Bearer ' + key})
    with urlopen(request, timeout=20) as response:
        workbench = json.load(response)
    assert len(workbench['recipes']) == 165
    assert len(workbench['affinities']) == 1565
    assert any(b['source_id'] == 'SRC-FOODLAB-2015' for b in workbench['books'])
    print('Passed: live readiness, owner library access, section counts and public access denial')


if __name__ == '__main__':
    main()
