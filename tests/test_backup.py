import json
from datetime import UTC, datetime
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

import pytest
from app.backup import create_backup, read_backup, restore_backup
from app.chef import respond
from app.db import ActionLogSession, Base, CookingRecord, make_engine, session_factory
from app.schemas import ChefRequest
from conftest import approve, chef_body, import_doc

CONSTITUTION = Path(__file__).resolve().parents[1] / "docs" / "CHEF_CONSTITUTION_0_1.md"


def snapshot(env, tmp_path):
    target = tmp_path / "snapshot.zip"
    create_backup(env["engine"], env["root"], target, CONSTITUTION)
    return target


def test_backup_restore_preserves_cited_answers(env, document, tmp_path):
    draft = import_doc(env, document)
    assert approve(env, draft).status_code == 200
    archive = snapshot(env, tmp_path)
    manifest, files = read_backup(archive)
    assert manifest["row_counts"]["sources"] == 1
    assert not any(".env" in name for name in files)
    engine = make_engine(f"sqlite+pysqlite:///{tmp_path / 'roundtrip_restore.sqlite'}")
    Base.metadata.create_all(engine)
    target = tmp_path / "vault_restore"
    try:
        assert restore_backup(engine, archive, target)["status"] == "restored"
        assert (target / "owner" / "note.md").read_bytes() == (env["root"] / "owner" / "note.md").read_bytes()
        with session_factory(engine)() as session:
            decision = respond(session, "owner", ChefRequest.model_validate(chef_body()))
        assert decision.citations[0].revision_id == draft["id"]
        assert decision.instruction == document["units"][0]["recommended_action"]
        with pytest.raises(ValueError, match="nonempty"):
            restore_backup(engine, archive, tmp_path / "second_restore")
    finally:
        engine.dispose()


def test_backup_checksum_and_path_guards(env, tmp_path):
    archive = snapshot(env, tmp_path)
    altered = tmp_path / "altered.zip"
    with ZipFile(archive) as original, ZipFile(altered, "w", ZIP_DEFLATED) as target:
        for info in original.infolist():
            target.writestr(info.filename, b"{}" if info.filename == "database.json" else original.read(info))
    with pytest.raises(ValueError, match="checksum"):
        read_backup(altered)
    unsafe = tmp_path / "unsafe.zip"
    with ZipFile(unsafe, "w") as target:
        target.writestr("../escape.md", "bad")
    with pytest.raises(ValueError, match="Unsafe"):
        read_backup(unsafe)


def test_backup_never_overwrites_or_includes_credentials(env, tmp_path):
    (env["root"] / ".env").write_text("PRIVATE_SECRET", encoding="utf-8")
    archive = snapshot(env, tmp_path)
    _, files = read_backup(archive)
    assert b"PRIVATE_SECRET" not in b"".join(files.values())
    with pytest.raises(FileExistsError):
        create_backup(env["engine"], env["root"], archive, CONSTITUTION)


def test_restore_refuses_ordinary_database_name(env, tmp_path):
    archive = snapshot(env, tmp_path)
    engine = make_engine(f"sqlite+pysqlite:///{tmp_path / 'ordinary.sqlite'}")
    try:
        with pytest.raises(ValueError, match="filename"):
            restore_backup(engine, archive, tmp_path / "vault_restore")
    finally:
        engine.dispose()


def test_backup_manifest_schema_rejected(env, tmp_path):
    archive = snapshot(env, tmp_path)
    changed = tmp_path / "future.zip"
    with ZipFile(archive) as original, ZipFile(changed, "w") as target:
        for info in original.infolist():
            data = original.read(info)
            if info.filename == "manifest.json":
                value = json.loads(data)
                value["schema_revision"] = "future"
                data = json.dumps(value).encode()
            target.writestr(info.filename, data)
    with pytest.raises(ValueError, match="schema"):
        read_backup(changed)


def test_backup_verify_rejects_missing_database(env, tmp_path):
    archive = snapshot(env, tmp_path)
    incomplete = tmp_path / "missing-database.zip"
    with ZipFile(archive) as original, ZipFile(incomplete, "w") as target:
        for info in original.infolist():
            if info.filename == "database.json":
                continue
            data = original.read(info)
            if info.filename == "manifest.json":
                manifest = json.loads(data)
                del manifest["files"]["database.json"]
                data = json.dumps(manifest).encode()
            target.writestr(info.filename, data)
    with pytest.raises(ValueError, match="required files"):
        read_backup(incomplete)


def test_backup_verify_rejects_consistently_incomplete_table_set(env, tmp_path):
    import hashlib

    archive = snapshot(env, tmp_path)
    altered = tmp_path / 'missing-table.zip'
    with ZipFile(archive) as original:
        contents = {info.filename: original.read(info) for info in original.infolist()}
    database = json.loads(contents['database.json'])
    del database['cooking_records']
    contents['database.json'] = json.dumps(database).encode()
    manifest = json.loads(contents['manifest.json'])
    del manifest['row_counts']['cooking_records']
    manifest['files']['database.json'] = {'size': len(contents['database.json']),
                                          'sha256': hashlib.sha256(contents['database.json']).hexdigest()}
    contents['manifest.json'] = json.dumps(manifest).encode()
    with ZipFile(altered, 'w') as target:
        for name, data in contents.items():
            target.writestr(name, data)
    with pytest.raises(ValueError, match='table set'):
        read_backup(altered)


def test_recovery_preserves_private_recipe_and_research_state(env, tmp_path):
    with session_factory(env['engine'])() as session:
        for owner in ('owner', 'other'):
            session.add(CookingRecord(owner_id=owner, cooking_id='library_private', revision=2,
                state={'kind': 'recipe_library', 'original': {'title': owner}, 'versions': [{'note': owner}]}, decision={}))
            session.add(CookingRecord(owner_id=owner, cooking_id='recipe_gap_private', revision=1,
                state={'kind': 'recipe_gap_research', 'notes': [{'text': owner}]}, decision={}))
        session.commit()
    archive = snapshot(env, tmp_path)
    engine = make_engine(f"sqlite+pysqlite:///{tmp_path / 'private_restore.sqlite'}")
    Base.metadata.create_all(engine)
    try:
        restore_backup(engine, archive, tmp_path / 'private_vault_restore')
        from app.config import Settings
        from app.main import create_app
        from fastapi.testclient import TestClient

        settings = Settings(_env_file=None, database_url=str(engine.url), vault_root=tmp_path / 'private_vault_restore',
                            api_keys={'x' * 24: {'user_id': 'owner', 'role': 'reviewer'},
                                      'y' * 24: {'user_id': 'other', 'role': 'reviewer'}})
        with TestClient(create_app(settings, engine)) as client:
            for owner, token in (('owner', 'x' * 24), ('other', 'y' * 24)):
                headers = {'Authorization': 'Bearer ' + token}
                items = client.get('/v1/recipes/library', headers=headers).json()['items']
                assert len(items) == 1 and items[0]['original']['title'] == owner
                notes = client.get('/v1/recipes/knowledge-gaps/research', headers=headers).json()['items']
                assert len(notes) == 1 and notes[0]['notes'][0]['text'] == owner
    finally:
        engine.dispose()


def test_older_schema_label_does_not_discard_present_action_data(env, tmp_path):
    with session_factory(env['engine'])() as session:
        session.add(ActionLogSession(owner_id='owner', id='action-1', recipe_id='recipe', linked_cooking_id='',
                                     revision=1, created_at=datetime.now(UTC)))
        session.commit()
    archive = snapshot(env, tmp_path)
    older = tmp_path / 'older.zip'
    with ZipFile(archive) as original, ZipFile(older, 'w') as target:
        for info in original.infolist():
            data = original.read(info)
            if info.filename == 'manifest.json':
                manifest = json.loads(data)
                manifest['schema_revision'] = '0002'
                data = json.dumps(manifest).encode()
            target.writestr(info.filename, data)
    engine = make_engine(f"sqlite+pysqlite:///{tmp_path / 'older_restore.sqlite'}")
    Base.metadata.create_all(engine)
    try:
        restore_backup(engine, older, tmp_path / 'older_vault_restore')
        with session_factory(engine)() as session:
            assert session.get(ActionLogSession, ('owner', 'action-1')) is not None
    finally:
        engine.dispose()
