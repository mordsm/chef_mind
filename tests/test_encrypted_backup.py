import sys

import pytest
from app.backup import read_backup, restore_backup
from app.db import Base, make_engine
from cryptography.exceptions import InvalidTag

from scripts.encrypted_backup import create, decrypt


@pytest.mark.skipif(sys.platform != "win32", reason="Windows DPAPI required")
def test_encrypted_backup_roundtrip_and_tampering(env, tmp_path):
    constitution = tmp_path / "constitution.md"
    constitution.write_text("test constitution", encoding="utf-8")
    archive = tmp_path / "backup.enc"
    create(env["engine"], env["root"], constitution, archive)
    assert b"test constitution" not in archive.read_bytes()
    assert read_backup(decrypt(archive))[1]["constitution.md"] == b"test constitution"
    engine = make_engine(f"sqlite+pysqlite:///{tmp_path / 'drill_restore.sqlite'}")
    Base.metadata.create_all(engine)
    try:
        assert restore_backup(engine, decrypt(archive), tmp_path / "vault_restore")["status"] == "restored"
    finally:
        engine.dispose()
    data = bytearray(archive.read_bytes())
    data[-1] ^= 1
    archive.write_bytes(data)
    with pytest.raises(InvalidTag):
        decrypt(archive)
