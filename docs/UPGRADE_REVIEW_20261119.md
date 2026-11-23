# Chef Mind upgrade: review and work plan (in progress)

**Status as of 22 November 2026:** Implementation is incomplete. The evidence and unresolved decisions below supersede earlier preliminary statements. This tracker records the work; it is not an acceptance of unfinished requirements.

Source: user-supplied Hebrew upgrade specification, 19 November 2026. Status: preliminary; classifications require further code and test review. User chose one integrated chef-led workflow that retains existing user controls and commands. Present substantive conflicts before changing them.

## Existing foundations

- FastAPI cooking coach supports user-directed steps, explicit completion, pause/resume and guest or owner-scoped persistence; voice intents route known Hebrew commands locally. Physical speech acceptance remains unverified (see SESSION_HANDOFF.md).
- Recipe snapshots preserve imported source material; the owner-scoped library retains originals, versions and assessments. Import classifies actions with keyword rules; full semantic enrichment is not established.
- Chef's culinary vault, ontology bridge and reviewed owner-scoped knowledge index exist. They are separate from C:/workspace/llm_wiki. LLM Wiki's instructions require index-first access, immutable raw sources, provenance, deduplication and controlled promotion. Its specified wiki/index.md and INDEX.md were not found at the root during this review; resolve the actual operational index and integration before choosing an adapter.
- Browser recognition supplies speech-to-text; local Piper and browser synthesis are options for speech output. Existing tests and browser harnesses cover parts of these flows; previous physical-device gaps remain.

## Requirements tracker

Status values: partial = evidence of a foundation, not full acceptance; new = no implementation established; review = behavior or integration still requires inspection. Each row groups related specification requirements and references its source sections.

| ID / section | Requirement | Status | Affected components | Development and acceptance check |
|---|---|---|---|---|
| R01 / 1–2 | Integrate chef leadership with existing user control; preserve behavior | review | coach, UI, voice | Map transitions and obtain decisions for material conflicts; regression existing workflows |
| R02 / 3 | Three adjustable guidance levels, default and temporary expansion | partial | state, guidance, settings, voice | Validate exact wording with user; change level without changing progress; always retain essential safety |
| R03 / 4 | Preserve/add Hebrew navigation, repeat, detail, why/how, tips, quantities, pause/resume, skip and timers | partial | voice intents/commands, UI | Map all existing aliases; test each command and current-state behavior; no regressions |
| R04 / 4.2 | Persist recipe, progress, reported actions, changes, timers, level, last explanation and tips | partial | journey state, guest storage, owner records | Reload and resume for both access modes; stale revision and timer checks |
| R05 / 5 | Separate instruction, guidance, tip and learning from importance | new | knowledge schema, guidance | Context-specific classification; safety survives concise mode |
| R06 / 6 | General/dish-specific tips, priority, timing and no unnecessary repetition | partial | current_tips, voice_proactive | Verify contextual applicability, food safety priority, timing and deduplication |
| R07 / 7 | Prepared why/how for all relevant actions; retrieve locally | partial | recipe enrichment, voice | Multi-action step test and model-call counter verifies no call during playback |
| R08 / 8 | LLM Wiki as central knowledge with links, deduplication and provenance | review | wiki integration, ontology, retrieval | Resolve real index and source of truth; preserve existing activated knowledge and permissions; unavailable-source handling |
| R09 / 8 | Applicability, version, review status and impact analysis | partial | ontology, knowledge lifecycle | Check linked recipes before source revisions; preserve contradictions and provenance |
| R10 / 9 | Existing recipe lookup before acquisition; import user/external recipe without invention | partial | dish discovery, recipe import | Saved-first and inaccessible source tests; preserve original snapshot |
| R11 / 9 | Decompose steps, quantities, timings, temperatures, dependencies and semantic techniques | partial | import, model provider | Structured extraction with UNKNOWN; semantic synonym examples and original retained |
| R12 / 9 | Context-aware wiki enrichment attached to correct action | new | enrichment, retrieval | Cholent multi-action test; no incompatible or late advice |
| R13 / 10 | Coverage checks, contradictions and unresolved safety/knowledge gaps | partial | gaps, import, safety | Detect missing why/how and applicability; prevent unsafe continuation |
| R14 / 10 | Search available sources, propose traceable sources and persist gap decisions | new | gap registry, sources, UI | Log checked sources, avoid repeated research, block or request explicit non-safety exception |
| R15 / 11 | Precompute repeated knowledge and measure model calls and reasons | partial | provider, enrichment, telemetry | Count per operation and verify deterministic cooking commands make no model calls |
| R16 / 12 | Recipe lifecycle and separate personal readiness/shared approval | partial | draft, library, knowledge review | Lifecycle transitions; no automatic shared publication |
| R17 / 13 | Pending draft reminders on entry, defer/edit/save/reject/delete | partial | draft API, UI | Reopen and defer; summarize many drafts; persistence and ownership |
| R18 / 14 | Personal and shared knowledge isolation and explicit promotion | partial | storage, auth, wiki | Two-user isolation; personal changes immediate; explicit shared approval |
| R19 / 14 | Future proposals, quality and approval authority | review | documentation, interfaces | Record open design questions; no complex community platform |
| R20 / 15 | Record reported changes, before/after values and skips; post-cooking choices | partial | action log, coach, library | All specified change types, no invented physical actions or mutation of original; preserve ratings |
| R21 / 16 | Preserve inventory and other existing features, without extending excluded scope | partial | UI, existing services | Existing regression suite and no removal |
| R22 / 17–20 | Staged implementation, rollback and complete requirements tracking | review | migrations, tests, documentation | Plan before code; per-stage verification, restore approach and final traceability |
| R23 / 18 | Automated, integration and Hebrew voice acceptance: cholent first, then multiple dish types | review | tests and browser harness | Exercise every scenario in section 18, preserve failed/skipped results and device limitations |

## Proposed implementation sequence

1. Finish detailed audit and trace every specification requirement to a behavior, file and test. Resolve conflicts and verify three-level wording with owner.
2. Establish regression baseline and safe rollback strategy that preserves existing uncommitted work. Add compatible state fields and guidance/voice support, with safety and no progression changes.
3. Resolve wiki indexing and source-of-truth integration; implement bounded, provenance-preserving access and reviewed reusable knowledge without copying personal information into shared knowledge.
4. Add intake enrichment, action linkage and persistent gaps; enforce safety and approval decisions. Instrument model calls.
5. Extend draft lifecycle, private/shared boundaries, reminders and reported-change review while preserving ratings and original recipes.
6. Run targeted tests after each stage and comprehensive regression and Hebrew browser acceptance, starting with cholent. Document untested real-device and rollback checks honestly.

Current working tree contains extensive pre-existing modified and untracked files. Do not reset, clean, overwrite or deploy them without understanding their state. That statement described the initial review only; subsequent implementation and test results are recorded below and in SESSION_HANDOFF.md.

## Wiki integration finding

LLM Wiki exposes `/query`, `/rag/query` and `/ask` through `app/api/routes.py`. Its hybrid local search (`app/services/hybrid_rag.py`) scans personal, research, business, competitive and development domains when `domain=all`; the inspected interface does not establish Chef user-scoped access. The LLM Wiki AGENTS.md requires index-first access and forbids unapproved private promotion. Therefore a direct global query is not an acceptable shared-knowledge integration without an authorization and provenance design. The existing Chef culinary vault and owner-scoped active index must remain available while this is addressed. This is an implementation and privacy constraint, not proof of an existing data leak.

## Implementation evidence — 2026-11-19

- R02/R03/R07: session level and device-local default; beginner adds a prepared how without dropping the original instruction. Temporary expand uses prepared how; concise request retains the full instruction when no reviewed concise version exists. Intermediate/experienced differentiation, cross-device defaults, semantic preparation and exact original labels remain open.
- R06/R14: requested/proactive tip repetition tracking, explicit user-supplied personal tips labeled unreviewed within the current step, and snapshot-only missing-field coverage. This coverage is not a wiki search, source verification, safety validation or persistent gap registry.
- R15: command routing exposes counters, but saved model-call counts and semantic-ingest costs have not been comprehensively measured.
- R18/R20: reported changes and explicit plan/step edits or voice skips are recorded in owner-scoped journey state. Per-change dispositions are stored privately by owner or in guest browser storage and shown in the personal recipe book. They do not publish, create an actual personal recipe version, or automatically apply natural-language quantity reports. Full private/shared knowledge integration and user-selective recipe version creation remain open.
- R22/R23: targeted and simulated-browser tests have run; full-suite run was started during ongoing edits and cannot alone establish the final tree. Physical-device tests and rollback rehearsal remain open.


## Continuation status ? 22 November 2026

The 19?20 November handoff records further work after the initial review. The following is a reconciliation of that record, not a fresh verification of the implementation:

- **R02/R03/R06/R07:** Guidance preferences are available per journey and as a device-local, identity-scoped default. Prepared step explanations can be retrieved locally; navigation uses the selected guidance level and proactive tips respect level/frequency preferences. Complete differentiated content, semantic preparation, cross-device defaults and validation of the proposed level labels remain open. Earlier targeted voice and simulated-browser checks passed; physical speech has not been verified.
- **R13/R14:** A consolidated owner-scoped view groups draft gaps by normalized step text and field. It is limited to 100 drafts and explicitly does not perform wiki or source searches or safety verification. Durable gap research, source proposals, decisions and safety blocking remain open.
- **R15:** Per-journey assistant adapter attempts are counted by provider and reason, including failures. Dish recognition and speech are excluded; savings have not been measured.
- **R17:** Pending reminders after explicit finish have owner-scoped storage for signed-in users and device-local guest storage. The user can defer, open the personal book or mark a reminder handled; this does not itself save, delete or approve sharing. Complete lifecycle choices and cross-device guest persistence remain open.
- **R18/R20:** Private change dispositions and history exist, but selecting changes does not yet create or update a personal recipe version, and shared approval/promotion is not implemented. Preserve owner isolation and the original recipe.
- **R22/R23:** A broad run reported 464 passed and 1 skipped, but started before later changes. A second run was reported to have at least one failure; its final result is unknown. Neither proves the current tree. Targeted checks and guest/signed-in browser checks reported in the handoff passed, but final regression, physical-device acceptance and rollback rehearsal remain open. A dedicated PostgreSQL test database was unavailable.

### Decisions awaiting the owner

1. **Personal auto-save:** Existing behavior automatically saves a personal recipe after the first completed step; the proposed draft lifecycle calls for an explicit save decision. Keep existing behavior until the owner decides. Options: preserve auto-save for personal use while requiring explicit shared approval (least disruptive); or defer personal saving until an explicit decision (closer to the proposed lifecycle but changes existing behavior). Neither option permits automatic sharing.
2. **Unresolved non-safety gaps:** Current recipes can be used immediately; the specification calls for an explicit decision before proceeding with an unresolved gap. Options: preserve immediate use with a clear warning (least disruptive but does not satisfy the proposed gate); or require an explicit per-recipe override for non-safety gaps (more protective but changes the existing flow). An unresolved safety risk must not be overridden as a non-safety gap. Preserve existing behavior pending the decision; do not imply that current coverage is a safety assessment.
3. **Guidance labels:** Beginner, intermediate and experienced were proposed, not recovered original wording. Confirm the intended wording before treating it as final.

### Next work and acceptance

Continue with independent work that does not decide these conflicts: audit existing implementation against each requirement, establish a safe owner-scoped wiki access and provenance design, and implement/test semantic intake and durable gap records incrementally. Then complete the explicitly approved lifecycle behavior, selective personal-version application and shared-review flow. Verify the final tree with targeted tests, the full suite, Hebrew browser scenarios including cholent and other dish types, and a documented rollback rehearsal. Record failures, skipped checks and actual model-call measurements; real microphone and device acceptance must be reported separately. Preserve the existing uncommitted work and do not deploy merely to verify locally.


## Wiki access audit and regression ? 22 November 2026

- `llm_wiki/app/services/hybrid_rag.py::search_local_vault` takes an overview-query fast path before applying its domain selection. A domain argument therefore must not be treated as a proven authorization boundary. Global search additionally includes personal and other domains. This is a code-inspection finding, not a demonstrated data leak. No cross-system connector has been enabled.
- `chef_mind/backend/app/knowledge.py::active_rows` filters by owner and active revision; this existing scoped index remains separate from Wiki. Any adapter needs an explicitly authorized shared corpus and owner-bound private retrieval, provenance and revision identity, and tests for overview queries and cross-owner leakage before use. Domain filtering alone is insufficient.
- The draft gap endpoint now recomputes snapshot coverage instead of trusting cached results and counts invalid snapshots as unassessed. Focused gap tests passed (2); expanded session-preferences, recipe-import and library-workbench tests passed (27); Ruff passed on the changed Python files. No browser, PostgreSQL, final full suite or actual wiki integration test was run. Coverage remains snapshot-only and is not a food-safety assessment.


## Implementation continuation ? 22 November 2026

- **R07/R11/R13:** A recipe step may carry up to five user-supplied action descriptions with why/how fields. Voice retrieves them locally when the step-level explanation is absent and identifies missing explanations. Intake permits explicit editing before attachment. These entries are labeled user-supplied and unverified; no automatic decomposition, verified applicability or completeness is implied. Coverage reports missing fields on listed actions and continues to report step-level gaps.
- **R13/R14/R18:** A signed-in owner can record bounded private gap notes and manually search only their own active Chef knowledge index. User-entered notes are explicitly unverified. Each successful search records exact query, date, scope, result limit and source/revision identifiers and hashes. Similarity candidates require human assessment; Wiki, external sources and food safety are not checked. The list is limited to the latest 100 draft snapshots and research records; invalid or duplicate-step-ID drafts are unassessed. Notes and searches use owner-scoped revision checks. Full external research, closure decisions and safety gates remain open. Guest notes are stored locally for the active recipe only; they do not sync across devices and do not search the knowledge index.
- **R20:** The personal book can apply an explicitly selected, exact-match ingredient quantity/substitution or addition to an editable version draft. No version is saved until the user chooses to save it; unmatched or other changes require manual editing. The original remains separate. Complete application for other change types and shared approval remain open.
- **Verification:** 65 targeted tests passed (session preferences, recipe import and voice commands); guest/signed-in recipe edit and desktop/mobile recipe import browser scripts passed with synthetic browser input. Ruff and JavaScript syntax passed for modified files. Full suite in progress; PostgreSQL and physical microphone not tested. These tests do not validate the LLM Wiki or establish food safety.
- **Deployment caution:** The previous handoff reports the running service may serve static assets from this working tree. No restart or deliberate deployment was performed; live visibility of changed static files is possible and has not been checked.

- Follow-up: repeated action names within one step have distinct position-based gap IDs; related recipe IDs are preserved in research history as the same gap is encountered. Eight focused gap/coverage checks passed. Seven subsequent gap/concurrency checks passed. An isolated file-backed SQLite concurrency test passed for simultaneous creation, two note updates, and note-versus-search updates; PostgreSQL concurrency remains untested. The guest browser scenario saved a selected quantity change as a personal version and confirmed the original was unchanged. The full suite began before these follow-up edits and cannot verify the final tree.

- Guest gap notes: active-recipe gaps and notes are stored in the browser only, with explicit unverified status and no Wiki or food-safety claim. Browser verification passed for save, reload and separation from signed-in data; a simulated local-storage failure retained the unsaved text and reported failure. The full suite predates these later changes.

- Guest localStorage writes use Web Locks when available; a two-tab browser scenario passed. Browsers without Web Locks show a warning and concurrent writes remain unprotected. Signed-in research records use revision checks.

- Guest notes and draft-history snapshots now use distinct localStorage keys per entry to preserve separate writes across tabs; legacy entries remain readable. Cross-tab and recovery browser checks are currently running. The SQLite coach lost-update race was fixed with revision-conditional updates; three focused concurrency tests passed. PostgreSQL remains untested.

- Subsequent concurrency review reproduced two SQLite coach races: competing updates to one journey and an older update arriving after a new journey started. Revision and active-journey conditions now guard the update atomically; four file-backed SQLite concurrency tests passed after the fix. PostgreSQL concurrency remains untested. A focused coach/voice/consent suite reported 69 passed, but started before a defensive timestamp fallback; superseded full suites report failures and have not finished.
- Guest notes now use unique localStorage entries rather than a shared-object write: the earlier shared-object/Web Locks approach failed intermittently across tabs. Legacy guest data remains readable. Guest draft recovery uses separate snapshot entries and supports paging beyond 30 items; recovery browser testing passed. The currently running personal-recipe browser check also covers paging through more than 30 gaps. Archived copies consume browser storage and are not synced.

- A bounded, fail-closed Wiki access and provenance design is recorded in `docs/WIKI_INTEGRATION_DESIGN_20261122.md`. It is a proposal only; no Wiki connector or approval authority has been enabled.

## Current reconciliation — 23 November 2026

This entry supersedes older verification and implementation statements above; the requirements remain incomplete unless explicitly noted.

- **R13/R14:** Signed-in owners can record gap research and save unverified proposals tied to a recorded candidate and exact source revision/hash. A proposal can be explicitly applied to a new personal recipe version after source, gap and recipe revision checks. This is not automatic semantic enrichment, safety validation or shared approval. Shared Wiki candidates cannot yet be applied through this workflow.
- **R08/R18:** Restricted shared-Wiki search is implemented separately from owner knowledge, but the actual Wiki root lacks the required `wiki/index.md` and `INDEX.md`. The real authorized shared corpus and access have not been established; live Wiki search is unavailable. Preserve personal/shared isolation.
- **R20:** Personal recipes support explicit version editing and restoration; the original is retained. Revision-conditional writes reject competing owner edits. Guest writes use Web Locks where available; without them concurrent writes remain unprotected and the UI warns users.
- **R22/R23:** Final-tree full regression passed: 492 passed, 3 skipped; full Ruff passed. Separate disposable PostgreSQL checks covered migrations, logical backup/restore and competing private recipe edits with owner isolation. Browser checks used simulated input. These results do not verify physical speech, a production backup or deployment.
- **Release gates:** A coordinated real database/Vault backup, isolated restore rehearsal, deployment configuration and revision confirmation, and physical phone/microphone acceptance remain open; see `RELEASE_READINESS.md`. No production migration, restart or release was performed in the latest work.
- **Next:** Continue independent implementation against the remaining requirements without resolving the recorded product conflicts implicitly. Establish authorized Wiki corpus/index access before enabling live retrieval; do not claim unverified source guidance is safe or reviewed.
