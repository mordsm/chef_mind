"""Local Windows-user-bound encrypted logical backups, without a plaintext archive."""

import argparse
import ctypes
import io
import json
import os
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from app.backup import (
    MAX_BYTES,
    json_bytes,
    manifest_for,
    read_backup,
    restore_backup,
    snapshot_database,
    snapshot_vault,
)
from app.config import Settings
from app.db import make_engine
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

MAGIC = b"CHEFENC1"


class Blob(ctypes.Structure):
    _fields_ = [("size", ctypes.c_uint32), ("data", ctypes.POINTER(ctypes.c_ubyte))]


def dpapi(data, decrypt=False):
    raw = (ctypes.c_ubyte * len(data)).from_buffer_copy(data)
    source, result = Blob(len(data), raw), Blob()
    crypt = ctypes.windll.crypt32
    fn = crypt.CryptUnprotectData if decrypt else crypt.CryptProtectData
    if not fn(ctypes.byref(source), None, None, None, None, 1, ctypes.byref(result)):
        raise ctypes.WinError()
    try:
        return ctypes.string_at(result.data, result.size)
    finally:
        free = ctypes.windll.kernel32.LocalFree
        free.argtypes = [ctypes.c_void_p]
        free.restype = ctypes.c_void_p
        free(result.data)


def create(engine, vault, constitution, path):
    import hashlib

    data, counts = snapshot_database(engine)
    files = snapshot_vault(vault)
    files.update({"database.json": data, "constitution.md": Path(constitution).read_bytes()})
    if sum(map(len, files.values())) > MAX_BYTES - 1_048_576:
        raise ValueError("Combined archive exceeds snapshot limit")
    manifest = manifest_for(files, counts, hashlib.sha256(files["constitution.md"]).hexdigest())
    buffer = io.BytesIO()
    with ZipFile(buffer, "w", ZIP_DEFLATED) as archive:
        for name, content in files.items():
            archive.writestr(name, content)
        archive.writestr("manifest.json", json_bytes(manifest))
    key, nonce = AESGCM.generate_key(bit_length=256), os.urandom(12)
    protected_key = dpapi(key)
    header = MAGIC + len(protected_key).to_bytes(4, "big") + protected_key + nonce
    encrypted = AESGCM(key).encrypt(nonce, buffer.getvalue(), header)
    with Path(path).open("xb") as output:
        output.write(header + encrypted)
    return manifest


def decrypt(path):
    data = Path(path).read_bytes()
    if len(data) > MAX_BYTES + 1024 * 1024 or not data.startswith(MAGIC):
        raise ValueError("Invalid encrypted archive")
    size = int.from_bytes(data[8:12], "big")
    end = 12 + size
    if size < 1 or end + 28 > len(data):
        raise ValueError("Invalid encrypted archive header")
    header, key, nonce = data[:end + 12], dpapi(data[12:end], decrypt=True), data[end:end + 12]
    return io.BytesIO(AESGCM(key).decrypt(nonce, data[end + 12:], header))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("operation", choices=("create", "verify", "restore"))
    parser.add_argument("archive", type=Path)
    parser.add_argument("--vault-target", type=Path)
    args = parser.parse_args()
    try:
        if args.operation == "create":
            settings = Settings()
            engine = make_engine(settings.database_url)
            try:
                create(engine, settings.vault_root, Path("docs/CHEF_CONSTITUTION_0_1.md"), args.archive)
            finally:
                engine.dispose()
        if args.operation == "restore":
            if args.vault_target is None:
                raise ValueError("Restore requires --vault-target")
            engine = make_engine(Settings().database_url)
            try:
                result = restore_backup(engine, decrypt(args.archive), args.vault_target)
            finally:
                engine.dispose()
            print(json.dumps(result))
        else:
            manifest, _ = read_backup(decrypt(args.archive))
            print(json.dumps({"status": "verified", "row_counts": manifest["row_counts"]}))
    except Exception as exc:  # noqa: BLE001 -- do not expose database credentials
        print(json.dumps({"status": "failed", "error_type": type(exc).__name__}))
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
