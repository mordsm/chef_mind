# Release readiness

Status: not yet verified for deployment. The working tree contains uncommitted changes, and local test results do not establish the state of any deployed service.

## Evidence available

- A disposable PostgreSQL 17/pgvector container and separate empty test/restore databases passed migration, vector workflow, logical backup and restore, and conflicting private recipe updates with owner isolation. The container was stopped afterwards. No production data was used.
- Isolated SQLite backup/recovery tests covered private recipe and research data, malformed archives and legacy data preservation. See `BACKUP_RECOVERY.md` for scope and limitations.
- Simulated browser tests have exercised recipe editing, voice navigation, timers and reload. They do not validate a real microphone or mobile operating system.
- The Compose API no longer runs migrations on startup; migration is an explicit operator action before serving traffic.
- Full regression: 492 passed, 3 skipped; full Ruff check passed. PostgreSQL-specific tests were exercised separately against disposable PostgreSQL as described above.

## Remaining gates

1. Make and verify a coordinated backup of the actual database and Vault, and protect the unencrypted archive. Guest browser data and the separate Wiki are outside that backup.
2. Rehearse recovery from that backup on an isolated PostgreSQL target with push, sync and model integrations disabled. Check owner isolation, recipe versions, active journeys and source citations.
3. Confirm the intended deployment environment, exact source revision, configuration, access controls and backup/rollback procedure. Migration must be explicitly executed after backup; verify `/ready` before directing traffic.
4. Complete physical phone/microphone acceptance if voice cooking is part of the release. Record limitations and unresolved product behavior, including guest writes without Web Locks and the unavailable Wiki index.

No restart, production migration, public release or cutover is performed by this document.
