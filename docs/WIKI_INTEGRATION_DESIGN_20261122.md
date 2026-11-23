# Chef Mind / LLM Wiki integration ? design, not implemented

## Objective and current boundary

Use reviewed reusable culinary knowledge for recipe enrichment while preserving source provenance and personal isolation. Chef Mind currently searches only the authenticated owner's active Chef knowledge index. It does not query LLM Wiki, and a similarity result is not an applicability or food-safety decision.

The inspected Wiki `HybridRAGService.search_local_vault` can scan several domains for `all` and handles overview queries before its domain filter. A domain parameter is therefore not an authorization boundary. Wiki's AGENTS.md requires index-first access, immutable raw sources and controlled promotion. Its named `wiki/index.md` / root `INDEX.md` were absent at the earlier review; their operational replacement and the actual approved shared corpus remain unverified. Do not connect the global search as a shortcut.

## Proposed narrow interface

1. Define an explicitly approved shared culinary catalog and an owner-bound personal catalog. A trusted server maps the authenticated Chef principal to the permitted personal scope; the browser cannot supply an owner identifier or arbitrary filesystem path. The shared catalog must be curated and explicitly designated shareable. No personal Wiki domain is implicitly shared.
2. Query an authorized catalog/index first, then fetch at most the necessary identified entries. Reject path traversal, symlinks escaping an authorized root, malformed records and unapproved content. If a required operational index or authorization mapping is absent, return `unavailable`; do not substitute global search or report an empty result as proof of absence.
3. Return candidates with stable source and knowledge-unit IDs, source revision, content hash, raw-source reference and license/review status, applicability conditions, exceptions and safety notes. Preserve contradictory candidates. Reject records with missing required provenance; do not infer clinical or food safety from similarity or approval status.
4. Keep the original recipe immutable. During explicit enrichment, attach candidate IDs and exact revisions to action-level proposals. A human or an approved deterministic policy must assess applicability, timing and safety before the proposal becomes guidance. Missing evidence remains a gap; a source-search failure remains distinguishable from zero candidates.
5. Persist search scope, query, timestamp, filters, result limits, version identifiers and failures under the requesting owner. Deduplicate by source identity plus revision/content hash; do not silently collapse different sources merely because their prose is similar. Detect superseded or unavailable revisions and mark dependent proposals for review rather than silently changing recipes.
6. Private tips, recipes and notes stay in their owner's store. A potential shared contribution is a separate proposal; publishing or promotion requires the existing human approval policy. This design does not define or grant approval authority.

## Implementation prerequisites

- Identify the real canonical Wiki index and confirm its relation to the shared culinary catalog and immutable raw references.
- Define a trusted service identity and authoritative ownership/permissions mapping. Prove isolation for all query paths, including overview and graph expansion.
- Define a minimal versioned read-only API or catalog manifest. Test behavior on unavailable Wiki, invalid paths, missing sources, retired revisions and incomplete provenance.
- Keep Chef's existing owner-scoped index available during integration; no automatic migration or replacement. Avoid automatic promotion or network access to unapproved sources.

## Acceptance

Two users with similarly named recipes must never see one another's private notes or catalog entries. Shared results must come only from the approved shared corpus. Tests must cover overview queries, cross-domain and graph expansion, path and symlink escapes, stale revisions, changed authorization, service failure, partial results and duplicate sources. Each attached suggestion must be traceable to its exact source version and remain visibly unverified for applicability and safety until separately reviewed. Run a rollback rehearsal before activation. Guest behavior and offline fallback need an explicit implementation and tests.
