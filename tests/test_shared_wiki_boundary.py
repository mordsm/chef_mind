import hashlib

from app.shared_wiki import search_shared_wiki


def test_shared_wiki_requires_index_approval_and_matching_raw_source(tmp_path):
    (tmp_path / 'wiki').mkdir()
    (tmp_path / 'shared').mkdir()
    (tmp_path / 'raw' / 'research').mkdir(parents=True)
    raw = tmp_path / 'raw' / 'research' / 'source.txt'
    raw.write_text('source', encoding='utf-8')
    digest = hashlib.sha256(raw.read_bytes()).hexdigest()
    (tmp_path / 'shared' / 'index.md').write_text('[[shared/onion|onion]]', encoding='utf-8')
    note = tmp_path / 'shared' / 'onion.md'
    note.write_text(f'''---
id: onion
title: Onion
domain: [culinary]
shared: true
share_policy: allowed
approval_status: APPROVED
verification_status: VERIFIED
sources: [raw/research/source.txt]
sha256: {digest}
---
Onion note.
''', encoding='utf-8')
    assert search_shared_wiki(tmp_path, 'onion')['status'] == 'TOOL_UNAVAILABLE'
    (tmp_path / 'wiki' / 'index.md').write_text('[[shared/index]]', encoding='utf-8')
    result = search_shared_wiki(tmp_path, 'onion')
    assert result['status'] == 'OK' and len(result['items']) == 1
    assert result['items'][0]['source_sha256'] == digest
    raw.write_text('changed', encoding='utf-8')
    assert search_shared_wiki(tmp_path, 'onion')['items'] == []
    note.write_text(note.read_text(encoding='utf-8').replace('approval_status: APPROVED',
                                                            'approval_status: PENDING'), encoding='utf-8')
    raw.write_text('source', encoding='utf-8')
    assert search_shared_wiki(tmp_path, 'onion')['items'] == []
    (tmp_path / 'raw' / 'personal').mkdir()
    (tmp_path / 'raw' / 'personal' / 'source.txt').write_text('source', encoding='utf-8')
    note.write_text(note.read_text(encoding='utf-8').replace('approval_status: PENDING',
                    'approval_status: APPROVED').replace('raw/research/source.txt', 'raw/personal/source.txt'),
                    encoding='utf-8')
    assert search_shared_wiki(tmp_path, 'onion')['items'] == []
